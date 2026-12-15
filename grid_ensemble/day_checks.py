import sys
from pathlib import Path
from shlex import split

from grid_ensemble.agents.do_nothing import DoNothingAgent
from grid_ensemble.battery.build_battery import manifest_digest
from grid_ensemble.contract import Propose, Verify
from grid_ensemble.control import SingleAgentRunner
from grid_ensemble.eval.check import GOLDEN_DIR, SEAM_DIR
from grid_ensemble.eval.run import battery_scenarios, run
from grid_ensemble.eval.scoring import Outcome
from grid_ensemble.eval.tracefile import read_trace, scenario_events, scenarios_in
from grid_ensemble.observability.models import ResultRow, TraceRecord
from grid_ensemble.rung_trace import steps_in


def read_rt() -> bool:
    seam_path = SEAM_DIR / "trace.jsonl"
    seam = read_trace(seam_path)
    # A null-valued scenario key is the same as no field: the seam is a reading
    # example (tasks/core/RT.md), not a record of the replayed chronic.
    tagged = all(record.get("scenario") is not None for record in seam)
    if tagged:
        scenario, = scenarios_in(seam)
        events = tuple(scenario_events(seam, scenario))
    else:
        scenario = battery_scenarios("dev")[0]
        events = tuple(TraceRecord.model_validate_json(line).root
                       for line in seam_path.read_text(encoding="utf-8").splitlines() if line.strip())
    artifacts = run(SingleAgentRunner(), [DoNothingAgent()], "dev", "rt",
                    GOLDEN_DIR / "prediction.json", Path("build/rungs/rt"), only_first=True)
    episode, = artifacts.scenarios
    replay = read_trace(artifacts.trace_path)
    matching = episode.scenario == scenario and (not tagged or replay[:len(seam)] == seam)
    has_pass = any(group and all(e.verdict == "PASS" for e in group) for group in (
        [e for e in step if isinstance(e, Verify)]
        for step in steps_in(events).values()
    ))
    print(f"Seam: {SEAM_DIR / 'trace.jsonl'}; result: {SEAM_DIR / 'result.json'}")
    if not tagged:
        print("The supplied seam is an untagged example, not evidence about the replayed chronic.")
    print(f"Replay: {artifacts.trace_path}; {scenario}: {episode.outcome.value} at step {episode.steps}")
    return matching and has_pass and episode.outcome == Outcome.GAME_OVER


def tournament(paths: list[str]) -> bool:
    rows = [ResultRow.model_validate_json(Path(path).read_bytes()) for path in paths]
    scenarios = set(battery_scenarios("full"))
    if (len({r.team for r in rows}) < 2 or len({r.team for r in rows}) != len(rows)
        or any(r.battery_id != "full" or r.manifest_digest != manifest_digest()
               or r.per_scenario.keys() != scenarios or r.worst != min(r.per_scenario.values()) for r in rows)):
        print("Provide one result per team from the same frozen full battery.", file=sys.stderr)
        return False
    for row in sorted(rows, key=lambda row: (-row.worst, -row.mean, row.team)):
        print(f"{row.team}: worst={row.worst:.3f}, mean={row.mean:.3f}")
    return True


def main(args: list[str]) -> int:
    task, trace, argument = args
    match task:
        case "RT":
            return 0 if read_rt() else 1
        case "MK":
            records = read_trace(trace)
            for scenario in scenarios_in(records):
                for event in scenario_events(records, scenario):
                    if isinstance(event, Propose) and event.agent_id == argument:
                        print(f"{scenario}, step {event.step}: {argument} proposed")
                        return 0
            print(f"No proposal from {argument}", file=sys.stderr)
            return 1
        case "TA":
            records = read_trace(trace)
            for scenario in scenarios_in(records):
                for step, events in steps_in(scenario_events(records, scenario)).items():
                    print(f"{scenario} step {step}: " + " → ".join(event.kind for event in events))
            print("Give your step, evidence, and fault id to the instructor to check.")
            return 0 if records else 1
        case "tournament":
            return 0 if tournament(split(argument)) else 1
        case _:
            return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
