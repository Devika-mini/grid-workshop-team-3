"""`validate_trace` accepts the golden order and names every broken rule."""

from typing import Literal

from grid_ensemble.contract import (
    EXPECTED_EVENT_ORDER,
    Commit,
    Fallback,
    LLMCall,
    Propose,
    Route,
    TraceEvent,
    Verify,
    validate_trace,
)
from grid_ensemble.rung_trace import check_verified, steps_in

PROPOSAL_ID = "p1"
DIGEST = "sha256:aaa"


def route(step: int = 1) -> Route:
    return Route(step=step, kind="route", regime="stressed", rho_max=0.9, gate="wide")


def propose(
    step: int = 1, agent_id: str = "greedy", proposal_id: str = PROPOSAL_ID, digest: str = DIGEST
) -> Propose:
    return Propose(
        step=step, kind="propose", agent_id=agent_id, confidence=0.5, rationale=None,
        proposal_id=proposal_id, action_digest=digest,
    )


def verify(
    step: int = 1,
    agent_id: str = "greedy",
    verdict: Literal["PASS", "REJECT"] = "PASS",
    proposal_id: str = PROPOSAL_ID,
    digest: str = DIGEST,
) -> Verify:
    return Verify(
        step=step, kind="verify", agent_id=agent_id, sim_rho_max=0.8, sim_done=False,
        sim_exception_count=0, verdict=verdict, proposal_id=proposal_id, action_digest=digest,
    )


def fallback(step: int = 1, *, emergency: bool = False, digest: str | None = None) -> Fallback:
    return Fallback(step=step, kind="fallback", from_agent="greedy", to_agent="do_nothing",
                    reason="rho", emergency=emergency, action_digest=digest)


def commit(
    step: int = 1,
    agent_id: str | None = "do_nothing",
    proposal_id: str = PROPOSAL_ID,
    digest: str = DIGEST,
) -> Commit:
    return Commit(
        step=step, kind="commit", agent_id=agent_id, arbitrator="rule",
        proposal_id=proposal_id, action_digest=digest,
    )


def llm_call(step: int = 1) -> LLMCall:
    return LLMCall(step=step, kind="llm_call", prompt_digest="sha256:ccc", latency_ms=120, tokens=80,
                   choice="do_nothing", valid=True)


def test_golden_order_is_constant() -> None:
    assert EXPECTED_EVENT_ORDER == ("route", "propose", "verify", "fallback", "commit")


def test_no_violation_when_golden_order() -> None:
    trace: list[TraceEvent] = [route(), propose(), verify(), fallback(), commit()]
    assert validate_trace(trace) == []


def test_no_violation_when_llm_call_before_commit_and_next_step_follows() -> None:
    trace: list[TraceEvent] = [route(), llm_call(), propose(), verify(), commit(), route(2), commit(2)]
    assert validate_trace(trace) == []


def test_violation_when_commit_does_not_match_the_verified_action() -> None:
    trace: list[TraceEvent] = [route(), propose(), verify(), commit(digest="sha256:other")]
    assert validate_trace(trace) == [
        "step 1 index 3: commit does not match a passing verify on proposal_id and action_digest"
    ]


def test_violation_when_commit_matches_a_rejected_verify() -> None:
    trace: list[TraceEvent] = [route(), propose(), verify(verdict="REJECT"), commit()]
    assert validate_trace(trace) == [
        "step 1 index 3: commit does not match a passing verify on proposal_id and action_digest"
    ]


def test_violation_when_verify_names_an_unproposed_id() -> None:
    trace: list[TraceEvent] = [route(), propose(), verify(proposal_id="ghost")]
    assert validate_trace(trace) == [
        "step 1 index 2: verify of a proposal_id not proposed in this step"
    ]


def test_commit_without_verify_is_legal_but_the_r3_rung_rejects_it() -> None:
    trace: list[TraceEvent] = [route(), propose(), commit()]
    assert validate_trace(trace) == []
    assert check_verified(steps_in(trace), no_action_digest="") is not None


def test_violation_when_route_after_commit() -> None:
    assert validate_trace([route(), propose(), commit(), route()]) == [
        "step 1 index 3: route after commit"
    ]


def test_violation_when_commit_before_propose() -> None:
    assert validate_trace([route(), commit(), propose()]) == [
        "step 1 index 2: propose after commit"
    ]


def test_violation_when_fallback_without_verify() -> None:
    assert validate_trace([route(), fallback(), commit()]) == [
        "step 1 index 1: fallback without verify"
    ]


def test_violation_when_two_commits() -> None:
    assert validate_trace([route(), propose(), commit(), commit()]) == [
        "step 1: 2 commits"
    ]


def test_violation_when_llm_call_after_commit() -> None:
    assert validate_trace([route(), commit(), llm_call()]) == [
        "step 1 index 2: llm_call after commit"
    ]


def test_violation_when_first_event_is_not_route() -> None:
    assert validate_trace([propose()]) == ["step 1 index 0: first event is propose, expected route"]


def test_emergency_fallback_commit_is_accepted_without_a_verify_of_the_veto() -> None:
    trace: list[TraceEvent] = [route(), propose(), verify(verdict="REJECT", digest="sha256:rejected"),
                               fallback(emergency=True, digest=DIGEST), commit()]
    assert validate_trace(trace) == []
    assert check_verified(steps_in(trace), no_action_digest=DIGEST) is None


def test_emergency_fallback_cannot_reuse_the_action_a_verify_rejected() -> None:
    trace: list[TraceEvent] = [route(), propose(), verify(verdict="REJECT"),
                               fallback(emergency=True, digest=DIGEST), commit()]
    assert check_verified(steps_in(trace), no_action_digest=DIGEST) is not None


def test_commit_of_a_rejected_proposal_without_an_emergency_fallback_is_a_violation() -> None:
    trace: list[TraceEvent] = [route(), propose(), verify(verdict="REJECT"), commit()]
    assert check_verified(steps_in(trace), no_action_digest="") is not None
