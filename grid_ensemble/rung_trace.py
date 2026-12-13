"""Trace predicates for the workshop checks; these never choose or apply an action."""

from collections.abc import Iterable
from typing import TypeAlias

from grid_ensemble.contract import Commit, Fallback, LLMCall, Propose, Route, TraceEvent, Verify

Step: TypeAlias = list[TraceEvent]


def steps_in(events: Iterable[TraceEvent]) -> dict[int, Step]:
    groups: dict[int, Step] = {}
    for event in events:
        groups.setdefault(event.step, []).append(event)
    return groups


def check_verified(steps: dict[int, Step], no_action_digest: str) -> str | None:
    """Every proposal is verified once; an all-rejected step must end in an emergency veto."""
    for step, group in steps.items():
        proposed: dict[str, str] = {}
        verified: set[str] = set()
        rejected: set[str] = set()
        rejected_digests: set[str] = set()
        emergency: str | None = None
        for event in group:
            match event:
                case Propose(agent_id=agent, action_digest=digest):
                    if agent in proposed:
                        return f"step {step}: use one proposal per agent so verify is unambiguous"
                    proposed[agent] = digest
                case Verify(agent_id=agent, verdict=verdict, action_digest=digest):
                    if agent not in proposed or agent in verified:
                        return f"step {step}: verify must check one earlier proposal exactly once"
                    verified.add(agent)
                    if verdict == "REJECT":
                        rejected.add(agent)
                        rejected_digests.add(digest)
                case Fallback(emergency=True, action_digest=digest):
                    emergency = digest
                case Commit(agent_id=agent, action_digest=digest):
                    all_rejected = verified == proposed.keys() and rejected == proposed.keys()
                    if emergency is not None:
                        if not all_rejected or (no_action_digest and emergency != no_action_digest):
                            return f"step {step}: emergency fallback without every proposal rejected"
                        if digest != emergency:
                            return f"step {step}: commit does not match the emergency fallback"
                        if digest in rejected_digests:
                            return f"step {step}: emergency fallback reuses an action a verify rejected"
                        continue
                    if not proposed or verified != proposed.keys():
                        return f"step {step}: not all proposals were verified before commit"
                    if agent is None or agent in rejected or proposed.get(agent) != digest:
                        return f"step {step}: commit does not match a passing proposal"
                case Route() | Fallback() | LLMCall():
                    continue
    return None


def check_llm(steps: dict[int, Step]) -> str | None:
    saw_call = False
    for step, group in steps.items():
        for index, event in enumerate(group):
            if not isinstance(event, LLMCall):
                continue
            saw_call = True
            before, after = group[:index], group[index + 1:]
            if event.valid:
                if not any(isinstance(e, Propose) and e.agent_id == event.choice for e in before):
                    return f"step {step}: LLM choice is not a current proposal id"
            elif not any(isinstance(e, Fallback) for e in after):
                return f"step {step}: invalid LLM choice was not followed by fallback"
    return None if saw_call else "no llm_call events"
