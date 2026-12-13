"""Rules for the order of trace events inside one step."""

from collections import defaultdict
from collections.abc import Sequence

from grid_ensemble.contract.events import TraceEvent

# The golden order of a step. `llm_call` is deliberately absent: the arbiter may be
# consulted anywhere before the commit.
EXPECTED_EVENT_ORDER: tuple[str, ...] = ("route", "propose", "verify", "fallback", "commit")

_ROUTE, _PROPOSE, _VERIFY, _FALLBACK, _COMMIT = EXPECTED_EVENT_ORDER


def validate_trace(events: Sequence[TraceEvent]) -> list[str]:
    """Return one message per rule broken; an empty list means the trace is well ordered."""
    by_step: dict[int, list[TraceEvent]] = defaultdict(list)
    for event in events:
        by_step[event.step].append(event)

    violations: list[str] = []
    for step, group in by_step.items():
        violations.extend(_validate_step(step, group))
    return violations


def _validate_step(step: int, group: Sequence[TraceEvent]) -> list[str]:
    def say(index: int, rule: str) -> str:
        return f"step {step} index {index}: {rule}"

    violations: list[str] = []
    if group[0].kind != _ROUTE:
        violations.append(say(0, f"first event is {group[0].kind}, expected {_ROUTE}"))

    commits = [i for i, event in enumerate(group) if event.kind == _COMMIT]
    if len(commits) > 1:
        violations.append(f"step {step}: {len(commits)} commits")
    commit_index = commits[0] if commits else len(group)

    proposed_ids = {event.proposal_id for event in group if event.kind == _PROPOSE}
    passing = {
        (event.proposal_id, event.action_digest)
        for event in group
        if event.kind == _VERIFY and event.verdict == "PASS"
    }
    emergency = {
        event.action_digest
        for event in group
        if event.kind == _FALLBACK and event.emergency and event.action_digest is not None
    }
    has_verify = any(event.kind == _VERIFY for event in group)

    for index, event in enumerate(group):
        after_commit = index > commit_index
        seen = [earlier.kind for earlier in group[:index]]
        match event.kind:
            case "route":
                if after_commit:
                    violations.append(say(index, "route after commit"))
            case "propose":
                if after_commit:
                    violations.append(say(index, "propose after commit"))
            case "verify":
                if event.proposal_id not in proposed_ids:
                    violations.append(say(index, "verify of a proposal_id not proposed in this step"))
            case "fallback":
                if after_commit:
                    violations.append(say(index, "fallback after commit"))
                elif _VERIFY not in seen and not event.emergency:
                    violations.append(say(index, "fallback without verify"))
            case "commit":
                if event.action_digest in emergency:
                    continue
                if has_verify and (event.proposal_id, event.action_digest) not in passing:
                    violations.append(
                        say(index, "commit does not match a passing verify on proposal_id and action_digest")
                    )
            case "llm_call":
                if after_commit:
                    violations.append(say(index, "llm_call after commit"))
    return violations
