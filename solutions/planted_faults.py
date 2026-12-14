from pathlib import Path
from typing import Final

from grid_ensemble.contract import Commit, Fallback, Propose, Route, Verify
from grid_ensemble.eval.tracefile import read_trace, scenario_events, scenarios_in, trace_line
from grid_ensemble.rung_trace import Step, steps_in

INVERTED: Final = "A17"
MISSING_VERIFY: Final = "B24"
UNVERIFIED_FALLBACK: Final = "C31"
DISCONNECTED_ROUTE: Final = "D46"


class FaultSiteMissing(ValueError):
    def __init__(self, fault_id: str) -> None:
        super().__init__(f"no eligible step for {fault_id}")


def _read(path: Path) -> tuple[str, dict[int, Step]]:
    records = read_trace(path)
    scenario, = scenarios_in(records)
    return scenario, steps_in(scenario_events(records, scenario))


def _write(path: Path, scenario: str, steps: dict[int, Step], changed: Step) -> None:
    target = changed[0].step
    _ = path.write_text("".join(
        trace_line(event)
        for step, group in steps.items() if abs(step - target) <= 1
        for event in (changed if step == target else group)
    ), encoding="utf-8")


def invert_confidence(path: Path) -> None:
    scenario, steps = _read(path)
    for group in steps.values():
        proposals = [event for event in group if isinstance(event, Propose)]
        if len(proposals) < 2:
            continue
        lowest = min(proposals, key=lambda p: p.confidence if p.confidence is not None else -1.0)
        for index, event in enumerate(group):
            if isinstance(event, Commit) and event.agent_id != lowest.agent_id:
                wrong = event.model_copy(update={"agent_id": lowest.agent_id, "action_digest": lowest.action_digest})
                _write(path, scenario, steps, [*group[:index], wrong, *group[index + 1:]])
                return
    raise FaultSiteMissing(INVERTED)


def remove_verify(path: Path) -> None:
    scenario, steps = _read(path)
    for group in steps.values():
        verifies = [event for event in group if isinstance(event, Verify)]
        if verifies and not any(isinstance(event, Fallback) for event in group):
            _write(path, scenario, steps, [event for event in group if not isinstance(event, Verify)])
            return
    raise FaultSiteMissing(MISSING_VERIFY)


def skip_to_unverified(path: Path) -> None:
    scenario, steps = _read(path)
    for group in steps.values():
        for index, event in enumerate(group):
            if not isinstance(event, Fallback) or event.from_agent is None:
                continue
            wrong_id = "reserve"
            wrong = event.model_copy(update={"to_agent": wrong_id})
            changed = [item.model_copy(update={"agent_id": wrong_id}) if isinstance(item, Commit) else item
                       for item in [*group[:index], wrong, *group[index + 1:]]]
            _write(path, scenario, steps, changed)
            return
    raise FaultSiteMissing(UNVERIFIED_FALLBACK)


def ignore_disconnected_line(path: Path) -> None:
    scenario, steps = _read(path)
    for group in steps.values():
        for index, event in enumerate(group):
            if isinstance(event, Route) and event.regime == "n-1" and event.rho_max <= 0.99:
                wrong = event.model_copy(update={"regime": "danger" if event.rho_max > 0.90 else "safe"})
                _write(path, scenario, steps, [*group[:index], wrong, *group[index + 1:]])
                return
    raise FaultSiteMissing(DISCONNECTED_ROUTE)
