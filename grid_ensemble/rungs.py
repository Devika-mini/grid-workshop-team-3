"""Run the workshop checks against real episodes and their saved traces."""

import sys
from collections.abc import Callable, Sequence
from contextlib import ExitStack, nullcontext
from dataclasses import dataclass
from datetime import UTC, datetime
from importlib import import_module
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from typing import Final, Literal, TypeAlias, assert_never, cast
from typing import ContextManager

from grid2op.Action import BaseAction
from grid2op.Environment import Environment
from grid2op.Observation import BaseObservation
from pydantic import TypeAdapter

from grid_ensemble.agents.do_nothing import DoNothingAgent
from grid_ensemble.battery.env import make_battery_env
from grid_ensemble.contract import Commit, Fallback, GridAgent, Propose, Route
from grid_ensemble.control import Context, Orchestrator, SingleAgentRunner
from grid_ensemble.contract.agent import action_digest
from grid_ensemble.eval.check import GOLDEN_DIR, TOKEN, _request
from grid_ensemble.eval.predictions import TIME_FORMAT, read_prediction
from grid_ensemble.eval.results import RunArtifacts
from grid_ensemble.eval.run import run
from grid_ensemble.eval.scoring import Outcome
from grid_ensemble.eval.tracefile import read_trace, scenario_events
from grid_ensemble.observability.auth import TokenPolicy
from grid_ensemble.observability.collector import make_server
from grid_ensemble.rung_trace import Step, check_llm, check_verified, steps_in

Rung: TypeAlias = Literal["R0", "R1", "R2", "R3", "R4", "R5"]
RUNGS: Final[tuple[Rung, ...]] = ("R0", "R1", "R2", "R3", "R4", "R5")
RUNG_BY_NAME: Final[dict[str, Rung]] = {rung: rung for rung in RUNGS}
Agents: TypeAlias = Sequence[GridAgent[BaseObservation, BaseAction]]
Build: TypeAlias = Callable[[Environment], tuple[Orchestrator, Agents]]
MODULES: Final = {
    "R1": "r1_regime", "R2": "r2_propose_arbitrate", "R3": "r3_verify_commit",
    "R4": "r4_fallback", "R5": "r5_llm_arbiter",
}


class RungFailure(AssertionError):
    """The rung did not meet an observable requirement."""


class NotImplementedRung(RungFailure):
    def __init__(self, rung: Rung) -> None:
        super().__init__(f"not implemented: {rung}")


@dataclass(frozen=True, slots=True)
class Reading:
    rho: float
    disconnected: bool


class ObservedRun(Orchestrator):
    """Capture actual inputs before calling the student's orchestrator."""

    def __init__(self, inner: Orchestrator) -> None:
        self.inner: Orchestrator = inner
        self.orchestrator_id: str = inner.orchestrator_id
        self.readings: dict[int, Reading] = {}

    def act(self, obs: BaseObservation, reward: float, done: bool, ctx: Context) -> BaseAction:
        self.readings[ctx.step] = Reading(float(obs.rho.max()), not bool(obs.line_status.all()))
        return self.inner.act(obs, reward, done, ctx)


def _load(rung: Rung, package: str) -> Build:
    name = f"{package}.{MODULES[rung]}"
    try:
        module = import_module(name)
    except ModuleNotFoundError as error:
        if error.name == name:
            raise NotImplementedRung(rung) from None
        raise
    if not module.__file__ or not Path(module.__file__).read_text(encoding="utf-8").strip():
        raise RungFailure(f"{rung}: expected a non-empty {name} module")
    candidate: object = getattr(module, "build", None)
    if not callable(candidate):
        raise RungFailure(f"{rung}: {name} must expose a callable build(env)")
    return cast(Build, candidate)
    return build


def _llm_setup(rung: Rung, package: str) -> ContextManager[None]:
    """The instructor's R5 reference talks to a stub on port 0; nothing else needs a model."""
    if rung != "R5" or package != "solutions":
        return nullcontext()
    from solutions.stub_llm import stub_llm_config

    return stub_llm_config()


def _r0(artifacts: RunArtifacts, steps: dict[int, Step], out: Path) -> None:
    if list(steps) != list(range(1, 21)) or any(
        not any(isinstance(event, Commit) and event.agent_id == "do_nothing" for event in group)
        for group in steps.values()
    ):
        raise RungFailure("R0: expected 20 do-nothing commits")
    prediction = read_prediction(GOLDEN_DIR / "prediction.json")
    predicted_at = TypeAdapter(str).validate_python(prediction.get("created_at"))
    if (not predicted_at.endswith("Z")
        or artifacts.result.created_at <= datetime.strptime(predicted_at, TIME_FORMAT).replace(tzinfo=UTC)
        or artifacts.result.manifest_digest != prediction.get("manifest_digest")):
        raise RungFailure("R0: the result must follow the UTC prediction for the same manifest")
    body = artifacts.result.model_dump_json(exclude={"prediction_digest"}).encode()
    with make_server(
        "127.0.0.1", 0, out / "collector", TokenPolicy(teams={}, instructor=TOKEN)
    ) as server:
        thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01})
        thread.start()
        try:
            port = server.server_port
            if _request(port, "POST", "/results", body, "application/json") != 400:
                raise RungFailure("R0: the collector accepted a missing prediction digest")
            status = _request(port, "POST", "/results", artifacts.result_path.read_bytes(), "application/json")
            if not 200 <= status < 300 or server.snapshot().results != (artifacts.result,):
                raise RungFailure("R0: expected exactly one leaderboard row")
        finally:
            server.shutdown()
            thread.join()


def _check_routes(steps: dict[int, Step], readings: dict[int, Reading]) -> None:
    if steps.keys() != readings.keys():
        raise RungFailure("R1: trace steps must match the observed steps")
    for step, group in steps.items():
        reading = readings[step]
        routes = [event for event in group if isinstance(event, Route)]
        expected = "n-1" if reading.disconnected or reading.rho > 0.99 else (
            "danger" if reading.rho > 0.9 else "safe"
        )
        if len(routes) != 1 or routes[0].regime != expected or routes[0].rho_max != reading.rho:
            raise RungFailure(f"R1: step {step} should route to {expected} at rho {reading.rho}")
        proposals = [event for event in group if isinstance(event, Propose)]
        if len(proposals) != 1 or not any(
            isinstance(event, Commit) and event.agent_id == proposals[0].agent_id
            and event.action_digest == proposals[0].action_digest for event in group
        ):
            raise RungFailure(f"R1: step {step} must use only the selected agent's proposal")


def check_rung(rung: Rung, out: Path, *, package: str = "orchestrators") -> RunArtifacts:
    """Run one check, writing artifacts under out; raise on failure."""
    prediction = GOLDEN_DIR / "prediction.json"
    readings: dict[int, Reading] = {}
    no_action_digest = ""
    if rung == "R0":
        artifacts = run(SingleAgentRunner(), [DoNothingAgent()], "dev", "r0", prediction,
                        out, max_steps=20, only_first=True)
    else:
        build = _load(rung, package)
        with _llm_setup(rung, package), make_battery_env() as setup_env:
            no_action_digest = action_digest(setup_env.action_space())
            orchestrator, agents = build(setup_env)
            observed = ObservedRun(orchestrator)
            artifacts = run(observed, agents, "dev", rung.lower(), prediction,
                            out, max_steps=60, only_first=True)
            readings = observed.readings
    episode = artifacts.scenarios[0]
    steps = steps_in(scenario_events(read_trace(artifacts.trace_path), episode.scenario))
    if not steps or episode.outcome == Outcome.TIMEOUT:
        raise RungFailure(f"{rung}: no usable episode")
    match rung:
        case "R0":
            _r0(artifacts, steps, out)
        case "R1":
            _check_routes(steps, readings)
        case "R2":
            if not any(len({e.agent_id for e in group if isinstance(e, Propose)}) >= 2
                       and sum(isinstance(e, Commit) for e in group) == 1 for group in steps.values()):
                raise RungFailure("R2: expected two proposing agents and one commit in a step")
        case "R3":
            if problem := check_verified(steps, no_action_digest):
                raise RungFailure(f"R3: {problem}")
        case "R4":
            if not any(isinstance(e, Fallback) for group in steps.values() for e in group):
                raise RungFailure(f"R4: no fallback on {episode.scenario}")
            baseline = check_rung("R3", out, package=package).scenarios[0]
            if episode.scenario != baseline.scenario or episode.steps <= baseline.steps:
                raise RungFailure(f"R4: {episode.scenario}: R4 survived {episode.steps}; R3 survived {baseline.steps}")
        case "R5":
            if problem := check_llm(steps):
                raise RungFailure(f"R5: {problem}")
        case unreachable:
            assert_never(unreachable)
    return artifacts


def main(args: list[str]) -> int:
    rung = RUNG_BY_NAME.get(args[0]) if len(args) == 1 else None
    if rung is None:
        print("usage: make rung R0|R1|R2|R3|R4|R5", file=sys.stderr)
        return 2
    out = Path("build/rungs") / rung.lower()
    out.mkdir(parents=True, exist_ok=True)
    try:
        with TemporaryDirectory(prefix="run-", dir=out) as work:
            artifacts = check_rung(rung, Path(work))
            for path in (artifacts.trace_path, artifacts.result_path, artifacts.scores_path):
                _ = (out / path.name).write_bytes(path.read_bytes())
    except RungFailure as error:
        print(error, file=sys.stderr)
        return 1
    print(f"{rung}: pass; trace: {out / 'trace.jsonl'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
