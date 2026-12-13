"""`Context`: the calls an orchestrator has, and the `Controller` that records them as trace events."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final, Literal, TypeAlias, final
from uuid import uuid4

from grid2op.Action import BaseAction
from grid2op.Observation import BaseObservation

from grid_ensemble.contract import (
    Commit,
    Fallback,
    GridAgent,
    Propose,
    Proposal,
    Route,
    TraceEvent,
    Verify,
    validate_trace,
)
from grid_ensemble.contract.agent import action_digest as action_fingerprint
from grid_ensemble.control.errors import ControlError, SimulateBudgetExceeded, TraceViolation
from grid_ensemble.eval.limits import Limits

Verdict: TypeAlias = Literal["PASS", "REJECT"]
DEFAULT_GATE: Final = "single"
# A simulated state passes when it survives and keeps every line at or below this loading.
MAX_ACCEPTED_RHO: Final = 1.0
_GAME_OVER_KEY: Final = "exception"


@dataclass(frozen=True, slots=True)
class _Verification:
    """The digest and verdict `verify` recorded for one minted proposal."""

    digest: str
    verdict: Verdict


@final
class Context:
    """One orchestrator's view of one step; each call records its trace event."""

    def __init__(self, controller: "Controller") -> None:
        self._controller: Controller = controller

    @property
    def step(self) -> int:
        """The 1-based number of the current step."""
        return self._controller.step

    @property
    def agents(self) -> list[GridAgent[BaseObservation, BaseAction]]:
        """The agents the controller was given, in the order they were passed."""
        return self._controller.agents

    def route(self, regime: str) -> None:
        """Record the measured regime and the gate the orchestrator chose."""
        self._controller.record(
            Route(kind="route", step=self.step, regime=regime,
                  rho_max=self._controller.rho_max(), gate=DEFAULT_GATE)
        )

    def collect(self, step: int) -> list[Proposal[BaseAction]]:
        """Ask every agent to propose; return the minted proposals in call order."""
        controller = self._controller
        minted: list[Proposal[BaseAction]] = []

        def sink(proposal: Proposal[BaseAction]) -> None:
            controller.minted[id(proposal)] = (proposal, proposal.proposal_id)
            minted.append(proposal)

        for agent in controller.agents:
            agent.propose(controller.obs, controller.do_nothing, controller.reward, sink)
        for proposal in minted:
            controller.record(
                Propose(
                    kind="propose",
                    step=step,
                    agent_id=proposal.agent_id,
                    confidence=proposal.confidence,
                    rationale=proposal.rationale,
                    proposal_id=proposal.proposal_id,
                    action_digest=action_fingerprint(proposal.action),
                )
            )
        return minted

    def verify(self, proposal: Proposal[BaseAction]) -> Verdict:
        """Simulate this step's minted proposal: PASS when it survives without overload."""
        controller = self._controller
        self._require_minted(proposal)
        if controller.simulated >= controller.limits.simulate_per_step:
            raise SimulateBudgetExceeded(controller.limits.simulate_per_step)
        digest = action_fingerprint(proposal.action)
        simulated, _, sim_done, info = controller.obs.simulate(proposal.action)
        controller.simulated += 1
        exceptions = info.get(_GAME_OVER_KEY) or []
        exception_count = len(exceptions) if isinstance(exceptions, (list, tuple)) else 0
        rho_max = None if sim_done else float(simulated.rho.max())
        survived = not sim_done and exception_count == 0
        verdict: Verdict = "PASS" if survived and rho_max is not None and rho_max <= MAX_ACCEPTED_RHO else "REJECT"
        controller.verifications[id(proposal)] = _Verification(digest, verdict)
        if verdict == "PASS":
            controller.last_verified = proposal.agent_id
        controller.record(
            Verify(
                kind="verify",
                step=controller.step,
                agent_id=proposal.agent_id,
                sim_rho_max=rho_max,
                sim_done=bool(sim_done),
                sim_exception_count=exception_count,
                verdict=verdict,
                proposal_id=proposal.proposal_id,
                action_digest=digest,
            )
        )
        return verdict

    def fallback(self, to_agent: str, reason: str) -> BaseAction:
        """Record an emergency veto and commit the do-nothing action in `to_agent`'s name."""
        controller = self._controller
        digest = action_fingerprint(controller.do_nothing)
        controller.record(
            Fallback(
                kind="fallback", step=self.step, from_agent=controller.last_verified,
                to_agent=to_agent, reason=reason, emergency=True, action_digest=digest,
            )
        )
        return controller.commit(to_agent, controller.do_nothing, uuid4().hex, digest)

    def commit(self, proposal: Proposal[BaseAction]) -> BaseAction:
        """Commit a minted proposal only when its action still matches its verification."""
        controller = self._controller
        self._require_minted(proposal)
        verification = controller.verifications.get(id(proposal))
        if verification is None:
            raise ControlError(f"step {self.step}: commit before verify for {proposal.proposal_id}")
        if verification.verdict == "REJECT":
            raise ControlError(f"step {self.step}: commit of a REJECT-verified proposal {proposal.proposal_id}")
        digest = action_fingerprint(proposal.action)
        if digest != verification.digest:
            raise ControlError(
                f"step {self.step}: proposal {proposal.proposal_id} action changed after verification"
            )
        return controller.commit(proposal.agent_id, proposal.action, proposal.proposal_id, digest)

    def _require_minted(self, proposal: Proposal[BaseAction]) -> None:
        """Refuse a proposal that is not the exact object an agent emitted in this step."""
        recorded = self._controller.minted.get(id(proposal))
        if recorded is None or recorded[0] is not proposal or recorded[1] != proposal.proposal_id:
            raise ControlError(
                f"step {self.step}: proposal {proposal.proposal_id} was not minted in this step; "
                "only the exact Proposal object an agent emitted may be verified or committed"
            )


@final
class Controller:
    """Owns one step's events, simulate budget and commit; `Context` is its only facade."""

    def __init__(self, agents: list[GridAgent[BaseObservation, BaseAction]], limits: Limits, arbitrator: str) -> None:
        self.agents: list[GridAgent[BaseObservation, BaseAction]] = list(agents)
        self.limits: Limits = limits
        self.arbitrator: str = arbitrator
        self.step: int = 0
        self.events: list[TraceEvent] = []
        self.simulated: int = 0
        self.committed: BaseAction | None = None
        self.last_verified: str | None = None
        self.minted: dict[int, tuple[Proposal[BaseAction], str]] = {}
        self.verifications: dict[int, _Verification] = {}
        self.scenario: str | None = None
        self.obs: BaseObservation
        self.reward: float
        self.do_nothing: BaseAction

    def begin(
        self,
        step: int,
        obs: BaseObservation,
        reward: float,
        do_nothing: BaseAction,
        scenario: str | None = None,
    ) -> Context:
        """Start a step; every agent is offered `do_nothing` as its base action."""
        self.step, self.obs, self.reward, self.do_nothing = step, obs, reward, do_nothing
        self.scenario = scenario
        self.events, self.simulated, self.committed, self.last_verified = [], 0, None, None
        self.minted, self.verifications = {}, {}
        return Context(self)

    def record(self, event: TraceEvent) -> None:
        """Append one event, stamped with the step's scenario; nothing may follow the commit."""
        if self.committed is not None:
            raise TraceViolation([f"step {self.step}: {event.kind} after commit"])
        if event.scenario is None and self.scenario is not None:
            event = event.model_copy(update={"scenario": self.scenario})
        self.events.append(event)

    def rho_max(self) -> float:
        """The highest line loading in the current observation."""
        return float(self.obs.rho.max())

    def commit(self, agent_id: str, action: BaseAction, proposal_id: str, action_digest: str) -> BaseAction:
        """Record the commit of `action` for `agent_id` and return the action."""
        self.record(
            Commit(
                kind="commit", step=self.step, agent_id=agent_id, arbitrator=self.arbitrator,
                proposal_id=proposal_id, action_digest=action_digest,
            )
        )
        self.committed = action
        return action

    def finish(self, returned: BaseAction) -> None:
        """Refuse the step when nothing was committed, the trace is out of order, or `act` returned another action."""
        if self.committed is None:
            raise TraceViolation([f"step {self.step}: no commit"])
        violations = validate_trace(self.events)
        if violations:
            raise TraceViolation(violations)
        if returned is not self.committed:
            raise ControlError(f"step {self.step}: act returned an action other than the committed one")
