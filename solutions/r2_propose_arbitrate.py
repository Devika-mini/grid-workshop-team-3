from __future__ import annotations

from grid2op.Action import BaseAction
from grid2op.Environment import Environment
from grid2op.Observation import BaseObservation

from grid_ensemble.agents.regime import regime_for
from grid_ensemble.contract import Proposal
from grid_ensemble.control import Context, Orchestrator
from grid_ensemble.rungs import Agents
from solutions.reference_agents import candidates


def confidence(proposal: Proposal[BaseAction]) -> float:
    return proposal.confidence if proposal.confidence is not None else -1.0


class ConfidenceArbiter(Orchestrator):
    """R2: prefer higher confidence, then the earlier agent; missing ranks last."""

    orchestrator_id: str = "R2"

    def act(self, obs: BaseObservation, reward: float, done: bool, ctx: Context) -> BaseAction:
        ctx.route(regime_for(obs))
        return ctx.commit(max(ctx.collect(ctx.step), key=confidence))


def build(env: Environment) -> tuple[Orchestrator, Agents]:
    return ConfidenceArbiter(), candidates(env)
