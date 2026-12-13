"""`Context` binds verify and commit to the exact proposal an agent emitted."""

from __future__ import annotations

import pytest
from grid2op.Action import BaseAction
from grid2op.Environment import Environment
from grid2op.Observation import BaseObservation

from grid_ensemble.agents.greedy_topology import _candidates
from grid_ensemble.contract import Emitter, GridAgent, Proposal, emitting, validate_trace
from grid_ensemble.contract.proposal import _mint_window
from grid_ensemble.control.context import Context, Controller
from grid_ensemble.control.errors import ControlError
from grid_ensemble.env import make_env
from grid_ensemble.eval.limits import Limits
from grid_ensemble.rung_trace import check_verified, steps_in


class EmittingAgent(GridAgent[BaseObservation, BaseAction]):
    """An agent that emits one preselected action."""

    agent_id: str = "emitting"

    def __new__(cls, action: BaseAction) -> "EmittingAgent":
        return super().__new__(cls)

    def __init__(self, action: BaseAction) -> None:
        self.action: BaseAction = action

    @emitting
    def propose(
        self,
        obs: BaseObservation,
        base_action: BaseAction,
        reward: float,
        emit: Emitter[BaseAction],
    ) -> None:
        _ = (obs, base_action, reward)
        emit(self.action, "stressed", confidence=0.5)


def _passing_action(env: Environment, obs: BaseObservation) -> BaseAction:
    for candidate in _candidates(env.action_space, obs):
        simulated, _, done, info = obs.simulate(candidate)
        exceptions = info.get("exception") or []
        if not done and not exceptions and float(simulated.rho.max()) <= 1.0:
            return candidate
    raise AssertionError("the development grid has no passing topology action at reset")


def _reject_action(env: Environment, obs: BaseObservation) -> BaseAction:
    """Disconnect every line, which violate the action rules and cannot be simulated."""
    return env.action_space({"set_line_status": [(line, -1) for line in range(obs.n_line)]})


def _step(env: Environment, obs: BaseObservation, action: BaseAction) -> tuple[Context, Controller, list[Proposal[BaseAction]]]:
    controller = Controller([EmittingAgent(action)], Limits(), "rule")
    ctx = controller.begin(1, obs, 0.0, env.action_space())
    ctx.route("stressed")
    return ctx, controller, ctx.collect(1)


def _forged(source: Proposal[BaseAction], action: BaseAction) -> Proposal[BaseAction]:
    with _mint_window():
        return Proposal(
            agent_id=source.agent_id,
            action=action,
            regime=source.regime,
            confidence=source.confidence,
            rationale=source.rationale,
            proposal_id=source.proposal_id,
            action_digest=source.action_digest,
        )


def test_commit_refuses_hand_made_proposal_with_a_verified_id() -> None:
    with make_env() as env:
        obs = env.reset()
        action = _passing_action(env, obs)
        ctx, _, proposals = _step(env, obs, action)
        assert ctx.verify(proposals[0]) == "PASS"
        with pytest.raises(ControlError, match="not minted in this step"):
            _ = ctx.commit(_forged(proposals[0], env.action_space()))


def test_commit_refuses_action_mutated_after_verify() -> None:
    with make_env() as env:
        obs = env.reset()
        action = _passing_action(env, obs)
        ctx, _, proposals = _step(env, obs, action)
        assert ctx.verify(proposals[0]) == "PASS"
        object.__setattr__(proposals[0], "action", env.action_space())
        with pytest.raises(ControlError, match="action changed after verification"):
            _ = ctx.commit(proposals[0])


def test_commit_refuses_a_reject_verified_proposal() -> None:
    with make_env() as env:
        obs = env.reset()
        ctx, _, proposals = _step(env, obs, _reject_action(env, obs))
        assert ctx.verify(proposals[0]) == "REJECT"
        with pytest.raises(ControlError, match="REJECT-verified"):
            _ = ctx.commit(proposals[0])


def test_emergency_veto_is_not_verified_and_its_commit_matches() -> None:
    with make_env() as env:
        obs = env.reset()
        ctx, controller, proposals = _step(env, obs, _reject_action(env, obs))
        assert ctx.verify(proposals[0]) == "REJECT"
        action = ctx.fallback("veto", "every proposal was rejected")
        assert action is controller.do_nothing
        assert [event.kind for event in controller.events].count("verify") == 1
        fallback = next(event for event in controller.events if event.kind == "fallback")
        commit = next(event for event in controller.events if event.kind == "commit")
        assert fallback.emergency is True
        assert fallback.action_digest == commit.action_digest
        assert validate_trace(controller.events) == []
        assert check_verified(steps_in(controller.events), no_action_digest="") is None


def test_commit_refuses_action_changed_in_place_after_verify() -> None:
    with make_env() as env:
        obs = env.reset()
        action = _passing_action(env, obs)
        ctx, _, proposals = _step(env, obs, action)
        assert ctx.verify(proposals[0]) == "PASS"
        line_status = proposals[0].action._set_line_status
        line_status[0] = -1 if line_status[0] != -1 else 1
        with pytest.raises(ControlError, match="action changed after verification"):
            _ = ctx.commit(proposals[0])
