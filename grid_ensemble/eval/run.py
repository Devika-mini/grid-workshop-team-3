"""Run one orchestrator over a battery, then write its trace, result and per-scenario scores.

    uv run python -m grid_ensemble.eval.run --battery dev --team demo \\
        --prediction eval/predictions/demo.json --out-dir eval/runs

The trace is JSON Lines where each event carries its `scenario`; the event models own
the field. Steps are numbered across the whole run so that a multi-scenario trace still
satisfies `validate_trace` when a collector reads it as one stream.
models are never changed. Steps are numbered across the whole run so that a multi-scenario
trace still satisfies `validate_trace` when a collector reads it as one stream.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from collections.abc import Sequence
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path
from time import perf_counter
from typing import Final

from grid2op.Action import BaseAction
from grid2op.Environment import Environment
from grid2op.Observation import BaseObservation

from grid_ensemble.agents.do_nothing import DoNothingAgent
from grid_ensemble.observability.config import load_config
from grid_ensemble.battery.build_battery import manifest_digest, read_selection
from grid_ensemble.battery.env import make_battery_env
from grid_ensemble.contract import GridAgent, TraceEvent
from grid_ensemble.control.context import Controller
from grid_ensemble.control.orchestrator import Orchestrator
from grid_ensemble.control.runner import SingleAgentRunner, reference_run
from grid_ensemble.eval.limits import load_limits
from grid_ensemble.eval.predictions import TIME_FORMAT, check_prediction, prediction_digest, utc_now
from grid_ensemble.eval.results import RunArtifacts, ScenarioRun
from grid_ensemble.eval.scoring import Outcome, final_score, raw_score, summarize
from grid_ensemble.eval.tracefile import RESULT_NAME, SCORES_NAME, TRACE_NAME, trace_line
from grid_ensemble.observability.client import post_result, post_trace
from grid_ensemble.observability.config import load_team
from grid_ensemble.observability.models import ResultRow

BATTERY_NAMES: Final = ("dev", "full")


def battery_scenarios(battery: str) -> list[str]:
    """The scenario ids of a named battery (`dev` or `full`), as recorded in `scenarios.toml`."""
    selection = read_selection()
    match battery:
        case "dev":
            return list(selection.dev)
        case "full":
            return list(selection.full)
        case _:
            raise ValueError(f"unknown battery {battery!r}; choose one of {BATTERY_NAMES}")


def _classify(done: bool, exception: object, steps: int, total: int, timed_out: bool) -> Outcome:
    if timed_out:
        return Outcome.TIMEOUT
    if done and not exception and steps >= total:
        return Outcome.COMPLETED
    if done:
        return Outcome.GAME_OVER
    return Outcome.TRUNCATED


def _reference_raw(env: Environment, scenario: str, max_steps: int | None) -> float:
    """The do-nothing raw score on `scenario`, played without a trace."""
    env.set_id(scenario)
    _ = env.reset()
    total = int(env.max_episode_duration())
    stop_at = total if max_steps is None else min(max_steps, total)
    steps = 0
    done = False
    exception: object = None
    timeout_s = load_limits().timeout_s
    started = perf_counter()
    timed_out = False
    while not done and steps < stop_at:
        if perf_counter() - started > timeout_s:
            timed_out = True
            break
        _, _, done, info = env.step(env.action_space())
        exception = info.get("exception")
        steps += 1
    return raw_score(_classify(done, exception, steps, total, timed_out), steps, total)


def _play(
    env: Environment,
    orchestrator: Orchestrator,
    agents: Sequence[GridAgent[BaseObservation, BaseAction]],
    scenario: str,
    first_step: int,
    max_steps: int | None,
) -> tuple[ScenarioRun, list[TraceEvent]]:
    """Play one scenario; return its raw facts and the events it produced."""
    limits = load_limits()
    env.set_id(scenario)
    obs: BaseObservation = env.reset()
    total = int(env.max_episode_duration())
    stop_at = total if max_steps is None else min(max_steps, total)
    controller = Controller(list(agents), limits, orchestrator.orchestrator_id)
    events: list[TraceEvent] = []
    step = 0
    reward = 0.0
    done = False
    exception: object = None
    started = perf_counter()
    timed_out = False
    while not done and step < stop_at:
        if perf_counter() - started > limits.timeout_s:
            timed_out = True
            break
        step += 1
        ctx = controller.begin(first_step + step, obs, reward, env.action_space(), scenario=scenario)
        action = orchestrator.act(obs, reward, done, ctx)
        controller.finish(action)
        events.extend(controller.events)
        obs, reward, done, info = env.step(action)
        exception = info.get("exception")
    outcome = _classify(done, exception, step, total, timed_out)
    raw = raw_score(outcome, step, total)
    return ScenarioRun(scenario, outcome, step, total, raw, raw, raw), events


def run(
    orchestrator: Orchestrator,
    agents: Sequence[GridAgent[BaseObservation, BaseAction]],
    battery: str,
    team: str,
    prediction_path: str | Path,
    out_dir: str | Path,
    *,
    max_steps: int | None = None,
    only_first: bool = False,
    post_url: str | None = None,
) -> RunArtifacts:
    """Play every scenario of `battery`, write the outputs and optionally post them."""
    scenarios = battery_scenarios(battery)
    if only_first:
        scenarios = scenarios[:1]
    if not scenarios:
        raise ValueError(f"battery {battery!r} selects no scenario")
    is_reference = reference_run(orchestrator, list(agents))
    directory = Path(out_dir) / f"{team}-{battery}"
    directory.mkdir(parents=True, exist_ok=True)
    trace_path, result_path = directory / TRACE_NAME, directory / RESULT_NAME
    scores_path = directory / SCORES_NAME

    runs: list[ScenarioRun] = []
    all_events: list[TraceEvent] = []
    first_step = 0
    with make_battery_env() as env, trace_path.open("w", encoding="utf-8") as stream:
        _ = env.seed(0)
        for scenario in scenarios:
            played, events = _play(env, orchestrator, agents, scenario, first_step, max_steps)
            reference_raw = played.raw if is_reference else _reference_raw(env, scenario, max_steps)
            final = final_score(played.outcome, played.steps, played.total_steps, reference_raw)
            runs.append(ScenarioRun(scenario, played.outcome, played.steps, played.total_steps,
                                    played.raw, reference_raw, final))
            for event in events:
                _ = stream.write(trace_line(event))
            all_events.extend(events)
            first_step += played.steps

    per_scenario = {item.scenario: item.final for item in runs}
    mean, worst = summarize(per_scenario)
    created = datetime.strptime(utc_now(), TIME_FORMAT).replace(tzinfo=UTC)
    row = ResultRow(
        team=team, rung=orchestrator.orchestrator_id, strategy=type(orchestrator).__name__,
        agent_ids=[agent.agent_id for agent in agents], battery_id=battery,
        manifest_digest=manifest_digest(), prediction_digest=prediction_digest(prediction_path),
        mean=mean, worst=worst, per_scenario=per_scenario, created_at=created,
    )
    _ = result_path.write_text(row.model_dump_json(indent=2) + "\n", encoding="utf-8")
    details = {
        item.scenario: {"outcome": item.outcome.value, "steps": item.steps,
                        "total_steps": item.total_steps, "raw": item.raw,
                        "reference_raw": item.reference_raw, "score": item.final}
        for item in runs
    }
    _ = scores_path.write_text(json.dumps(details, indent=2) + "\n", encoding="utf-8")

    written = json.loads(result_path.read_text(encoding="utf-8"))
    violations = check_prediction(prediction_path, written)
    if violations:
        raise ValueError("result disagrees with its prediction: " + "; ".join(violations))
    if post_url:
        post_result(row, post_url)
        post_trace(team, all_events, post_url)
    return RunArtifacts(trace_path, result_path, scores_path, row, tuple(all_events), tuple(runs))

def _result_digest(row: ResultRow) -> str:
    """The same canonical-JSON digest the collector uses to ignore a retried post."""
    canonical = json.dumps(row.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))
    return sha256(canonical.encode()).hexdigest()


def _git(repo: Path, *argv: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", "-C", str(repo), *argv], capture_output=True, text=True, timeout=120)


def commit_and_push(row: ResultRow, prediction_path: str | Path, run_dir: str | Path) -> None:
    """Commit the run directory and the prediction file, then push the current branch.

    The default result transport: the rung check is local and already done, so a
    failed push is a warning, never a failed run.
    """
    top = _git(Path.cwd(), "rev-parse", "--show-toplevel")
    if top.returncode != 0:
        print(f"warning: result kept in {run_dir}; not inside a git repository — the rung check is already done")
        return
    repo = Path(top.stdout.strip())
    targets: list[Path] = []
    for candidate in (Path(prediction_path), Path(run_dir)):
        resolved = candidate.resolve()
        if resolved.is_dir():
            targets.extend(sorted(resolved.rglob("*")))
        elif resolved.exists():
            targets.append(resolved)
        else:
            print(f"warning: {candidate} not found; skipping it in the result commit")
    inside = [path for path in targets if path.is_file() and repo in path.parents]
    if not inside:
        print(f"warning: result kept in {run_dir}; nothing to commit inside the repository — the rung check is already done")
        return
    _ = _git(repo, "add", "--", *[str(path) for path in inside])
    message = f"result: {row.team}/{row.battery_id} {row.rung} digest={_result_digest(row)[:12]}"
    committed = _git(repo, "commit", "-m", message)
    if committed.returncode != 0:
        print(f"warning: result kept in {run_dir}; commit failed ({committed.stderr.strip()[:120]}) — the rung check is already done")
        return
    branch = _git(repo, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
    upstream = _git(repo, "rev-parse", "--abbrev-ref", "--symbolic-full-name", f"@{{u}}")
    pushed = (
        _git(repo, "push")
        if upstream.returncode == 0
        else _git(repo, "push", "-u", "origin", "HEAD")
    )
    if pushed.returncode != 0:
        print(
            f"warning: result kept in {run_dir}; push when online — the rung check is already done "
            f"(branch {branch}: {pushed.stderr.strip()[:120]})"
        )
    else:
        print(f"result pushed: {message} (branch {branch})")


def _parse(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    _ = parser.add_argument("--battery", choices=BATTERY_NAMES, default="dev")
    _ = parser.add_argument("--team", default=None, help="defaults to the configured COLLECTOR_TEAM")
    _ = parser.add_argument("--prediction", required=True)
    _ = parser.add_argument("--out-dir", default="eval-runs")
    _ = parser.add_argument("--max-steps", type=int, default=None)
    _ = parser.add_argument("--first-only", action="store_true")
    _ = parser.add_argument("--post", action="store_true", help="HTTP transport only: post even if the config is incomplete")
    _ = parser.add_argument("--no-post", action="store_true", help="no transport for this run: neither push nor post")
    _ = parser.add_argument("--transport", choices=("git", "http", "none"), default=None,
                            help="result transport (default: git; env GRID_TRANSPORT overrides)")
    return parser.parse_args(argv)

def main(argv: list[str] | None = None) -> int:
    """Run rung R0 (one do-nothing agent) so the harness can be checked end to end."""
    args = _parse(argv if argv is not None else sys.argv[1:])
    config = load_config()
    team = args.team or (config[2] if config else "") or load_team()
    if not team:
        raise SystemExit("--team is required (or run make setup first)")
    transport = args.transport or os.environ.get("GRID_TRANSPORT", "git").lower()
    if args.no_post:
        transport = "none"
    if transport == "http":
        if config is not None:
            post_url: str | None = config[0]
        elif args.post:
            raise SystemExit("--post given but no collector configured: run make setup first")
        else:
            post_url = None
    else:
        post_url = None
    artifacts = run(SingleAgentRunner(), [DoNothingAgent()], args.battery, team,
                    args.prediction, args.out_dir, max_steps=args.max_steps,
                    only_first=args.first_only, post_url=post_url)
    print(f"mean={artifacts.result.mean} worst={artifacts.result.worst} -> {artifacts.trace_path.parent}")
    if transport == "git":
        commit_and_push(artifacts.result, args.prediction, artifacts.trace_path.parent)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
