"""Exercise decision boundaries and trace integrity beyond the single rung scenario."""

from dataclasses import dataclass
from types import SimpleNamespace

import numpy as np
import pytest

from grid_ensemble.contract import Emitter, GridAgent, emitting
from grid_ensemble.control.context import Controller
from grid_ensemble.control.errors import ControlError
from grid_ensemble.eval.limits import Limits
from grid_ensemble.rung_trace import check_verified, steps_in
from orchestrators.line_relief import LineReliefAgent
from orchestrators.r1_regime import RegimeRouter
from orchestrators.r2_propose_arbitrate import ConfidenceArbiter
from orchestrators.r3_verify_commit import VerifiedArbiter
from orchestrators.r4_fallback import RecoveryArbiter


@dataclass(frozen=True)
class Action:
    name: str


class Observation:
    def __init__(self, rho=0.8, connected=True, rejected=()):
        self.rho = np.array([rho], dtype=np.float64)
        self.line_status = np.array([connected])
        self.rejected = set(rejected)
        self.simulated = []

    def simulate(self, action):
        self.simulated.append(action.name)
        return SimpleNamespace(rho=np.array([1.1 if action.name in self.rejected else 0.8])), 0, False, {}


class FixedAgent(GridAgent[Observation, Action]):
    agent_id = "fixed"

    def __init__(self, agent_id, action, confidence=None, count=1, fail=False):
        self.agent_id, self.action, self.confidence = agent_id, action, confidence
        self.count, self.fail, self.calls = count, fail, 0

    @emitting
    def propose(self, obs, base_action, reward, emit: Emitter[Action]):
        self.calls += 1
        if self.fail:
            raise RuntimeError("policy failed")
        for _ in range(self.count):
            emit(self.action, "agent-label", confidence=self.confidence)


def controller_for(orchestrator, agents, obs, budget=8):
    controller = Controller(agents, Limits(simulate_per_step=budget), orchestrator.orchestrator_id)
    ctx = controller.begin(1, obs, 0.0, Action("no-change"))
    return controller, ctx


def act(orchestrator, agents, obs, budget=8):
    controller, ctx = controller_for(orchestrator, agents, obs, budget)
    action = orchestrator.act(obs, 0.0, False, ctx)
    controller.finish(action)
    assert sum(event.kind == "commit" for event in controller.events) == 1
    return action, controller


@pytest.mark.parametrize("rho,connected,expected,chosen", [
    (0.90, True, "safe", "do_nothing"),
    (0.900001, True, "danger", "ljn_heuristic"),
    (0.99, True, "danger", "ljn_heuristic"),
    (0.990001, True, "n-1", "ljn_heuristic"),
    (0.2, False, "n-1", "ljn_heuristic"),
])
def test_router_boundaries_collect_only_selected_agent(rho, connected, expected, chosen):
    agents = [FixedAgent(name, Action(name)) for name in ("do_nothing", "ljn_heuristic")]
    _, controller = act(RegimeRouter(), agents, Observation(rho, connected))
    assert controller.events[0].regime == expected
    assert [(event.agent_id) for event in controller.events if event.kind == "propose"] == [chosen]
    assert [agent.calls for agent in agents] == [int(agent.agent_id == chosen) for agent in agents]
    assert controller.agents == agents
    assert controller.events[-1].agent_id == chosen


def test_router_restores_the_original_list_when_agent_fails():
    agents = [FixedAgent("do_nothing", Action("safe"), fail=True), FixedAgent("ljn_heuristic", Action("stress"))]
    obs = Observation()
    controller, ctx = controller_for(RegimeRouter(), agents, obs)
    original_list = ctx.agents
    with pytest.raises(RuntimeError, match="policy failed"):
        RegimeRouter().act(obs, 0.0, False, ctx)
    assert ctx.agents is original_list
    assert controller.agents == agents


@pytest.mark.parametrize("confidences,winner", [
    ((0.2, 0.8), "second"),
    ((0.5, 0.5), "first"),
    ((None, None), "first"),
    ((None, -1.0), "second"),
    ((float("nan"), 0.0), "second"),
    ((float("inf"), 0.0), "second"),
])
def test_confidence_ties_missing_and_nonfinite_values(confidences, winner):
    agents = [FixedAgent(name, Action(name), confidence) for name, confidence in zip(("first", "second"), confidences)]
    obs = Observation()
    action, controller = act(ConfidenceArbiter(), agents, obs)
    assert action.name == winner
    assert obs.simulated == [winner]
    assert sum(event.kind == "propose" for event in controller.events) == 2


def test_verified_arbiter_checks_every_proposal_and_chooses_best_passing():
    agents = [
        FixedAgent("rejected", Action("bad"), 0.9),
        FixedAgent("lower", Action("good"), 0.2),
        FixedAgent("higher", Action("better"), 0.8),
    ]
    obs = Observation(rejected=["bad"])
    action, controller = act(VerifiedArbiter(), agents, obs)
    assert action.name == "better"
    assert obs.simulated == ["bad", "good", "better"]
    assert check_verified(steps_in(controller.events), "") is None


@pytest.mark.parametrize("orchestrator", [VerifiedArbiter(), RecoveryArbiter()])
def test_all_rejected_actions_produce_an_explicit_emergency_veto(orchestrator):
    agents = [FixedAgent(name, Action(name)) for name in ("first", "second")]
    action, controller = act(orchestrator, agents, Observation(rejected=["first", "second"]))
    assert action.name == "no-change"
    fallback = controller.events[-2]
    assert fallback.kind == "fallback" and fallback.emergency
    assert fallback.to_agent == "veto"
    assert fallback.action_digest == controller.events[-1].action_digest
    assert check_verified(steps_in(controller.events), "") is None


@pytest.mark.parametrize("orchestrator", [VerifiedArbiter(), RecoveryArbiter()])
def test_rejected_no_change_action_cannot_be_reused_as_veto(orchestrator):
    agents = [FixedAgent("idle", Action("no-change"))]
    obs = Observation(rejected=["no-change"])
    controller, ctx = controller_for(orchestrator, agents, obs)
    with pytest.raises(ControlError, match="no safe veto"):
        orchestrator.act(obs, 0.0, False, ctx)
    assert controller.committed is None


def test_recovery_switch_records_rejected_source_and_passing_destination():
    agents = [FixedAgent("primary", Action("bad"), 0.9), FixedAgent("recovery", Action("good"), 0.1)]
    action, controller = act(RecoveryArbiter(), agents, Observation(rejected=["bad"]))
    assert action.name == "good"
    assert [event.kind for event in controller.events] == ["route", "propose", "propose", "verify", "verify", "fallback", "commit"]
    fallback, commit = controller.events[-2:]
    assert fallback.from_agent == "primary" and fallback.to_agent == "recovery"
    assert not fallback.emergency
    assert fallback.action_digest == commit.action_digest
    assert check_verified(steps_in(controller.events), "") is None


def test_recovery_does_not_switch_when_preferred_action_passes():
    agents = [FixedAgent("primary", Action("good")), FixedAgent("recovery", Action("other"))]
    obs = Observation()
    action, controller = act(RecoveryArbiter(), agents, obs)
    assert action.name == "good" and obs.simulated == ["good"]
    assert not any(event.kind == "fallback" for event in controller.events)


@pytest.mark.parametrize("orchestrator", [VerifiedArbiter(), RecoveryArbiter()])
def test_duplicate_proposals_and_verification_budget_fail_before_simulation(orchestrator):
    obs = Observation()
    duplicate = [FixedAgent("duplicated", Action("bad"), count=2)]
    _, ctx = controller_for(orchestrator, duplicate, obs)
    with pytest.raises(ControlError, match="at most one"):
        orchestrator.act(obs, 0.0, False, ctx)
    agents = [FixedAgent(name, Action(name)) for name in ("first", "second")]
    _, ctx = controller_for(orchestrator, agents, obs, budget=1)
    with pytest.raises(ControlError, match="only 1 remain"):
        orchestrator.act(obs, 0.0, False, ctx)
    assert obs.simulated == []


@pytest.mark.parametrize("cooldown,maintenance,expected", [
    ([0, 0, 0], [-1, -1, -1], [(1, 1)]),
    ([0, 0, 0], [-1, 1, -1], [(2, -1)]),
    ([0, 1, 1], [-1, -1, -1], [(0, -1)]),
    ([1, 1, 1], [-1, -1, -1], None),
])
def test_line_relief_obeys_cooldowns_and_imminent_maintenance(cooldown, maintenance, expected):
    calls = []

    def action_space(payload):
        calls.append(payload["set_line_status"])
        return Action("switch")

    obs = SimpleNamespace(
        rho=np.array([0.9, 0.0, 1.1]),
        line_status=np.array([True, False, True]),
        time_before_cooldown_line=np.array(cooldown),
        time_next_maintenance=np.array(maintenance),
    )
    base = Action("no-change")
    proposals = []
    LineReliefAgent(action_space).propose(obs, base, 0.0, proposals.append)
    assert len(proposals) == 1
    assert calls == ([expected] if expected is not None else [])
    if expected is None:
        assert proposals[0].action is base
