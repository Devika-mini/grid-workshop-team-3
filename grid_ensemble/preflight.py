"""Run with `make preflight` to verify five do-nothing steps and one post to the collector."""

import os
import sys
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from typing import Final

from grid_ensemble.agents.do_nothing import DoNothingAgent
from grid_ensemble.battery.build_battery import manifest_digest
from grid_ensemble.contract import Route, TraceEvent
from grid_ensemble.control.context import Controller
from grid_ensemble.control.runner import SingleAgentRunner
from grid_ensemble.env import ENV_NAME, make_env
from grid_ensemble.eval.limits import load_limits
from grid_ensemble.eval.predictions import prediction_digest, write_prediction
from grid_ensemble.observability.client import CollectorError, post_result, post_trace
from grid_ensemble.observability.models import ResultRow

STEPS: Final = 5
TEAM: Final = "preflight"


class PreflightError(RuntimeError):
    """The smoke test could not complete its five steps."""


def _steps() -> tuple[str, list[TraceEvent], str, float]:
    """Play five steps through the contract; return a summary, the events, the last regime, the seconds."""
    started = perf_counter()
    runner = SingleAgentRunner()
    controller = Controller([DoNothingAgent()], load_limits(), runner.orchestrator_id)
    events: list[TraceEvent] = []
    reward = 0.0
    regime = ""
    with make_env() as env:
        _ = env.seed(0)
        obs = env.reset()
        for step in range(1, STEPS + 1):
            ctx = controller.begin(step, obs, reward, env.action_space())
            action = runner.act(obs, reward, False, ctx)
            controller.finish(action)
            events.extend(controller.events)
            obs, reward, done, _ = env.step(action)
            regime = next(e.regime for e in reversed(controller.events) if isinstance(e, Route))
            if done and step < STEPS:
                raise PreflightError(f"Grid2Op episode ended after {step} of {STEPS} steps.")
        backend = type(env.backend).__name__.split("_", 1)[0]
        summary = f"{ENV_NAME} | {backend} | {env.n_sub} substations, {env.n_line} lines"
    return summary, events, regime, perf_counter() - started


def _row(prediction: Path) -> ResultRow:
    return ResultRow(
        team=TEAM, rung="preflight", strategy=SingleAgentRunner.__name__, agent_ids=["do_nothing"],
        battery_id="dev", manifest_digest=manifest_digest(), prediction_digest=prediction_digest(prediction),
        mean=0.0, worst=0.0, per_scenario={"preflight": 0.0}, created_at=datetime.now(UTC),
    )


def _post(events: list[TraceEvent]) -> str:
    """Write a prediction first, then post one result row carrying its digest, and one trace."""
    url = os.environ.get("COLLECTOR_URL", "")
    if not url:
        return "COLLECTOR_URL is not set: posted no result and no trace"
    with TemporaryDirectory(prefix="preflight-") as work:
        prediction = Path(work) / "prediction.json"
        _ = write_prediction(prediction, TEAM, "preflight", "dev", predicted_mean=0.0, predicted_worst=0.0,
                             note="preflight: five do-nothing steps on the bundled development grid")
        post_result(_row(prediction), url)
        post_trace(TEAM, events, url)
    return f"posted one result row and one trace to {url}"


def main() -> int:
    """Apply one contract proposal per step, report the last regime, then post when a collector is set."""
    try:
        summary, events, regime, elapsed = _steps()
        print(f"{summary} | steps={STEPS} | {regime=} | {elapsed:.3f} s")
        posted = _post(events)
    except (PreflightError, CollectorError) as error:
        print(f"preflight failed: {error}", file=sys.stderr)
        return 1
    print(posted)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
