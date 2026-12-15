"""R3: separate confidence from feasibility by verifying every proposal."""

from __future__ import annotations

from grid2op.Action import BaseAction
from grid2op.Environment import Environment
from grid2op.Observation import BaseObservation

from grid_ensemble.agents.greedy_topology import GreedyTopologyAgent
from grid_ensemble.contract import GridAgent
from grid_ensemble.control import Context, Orchestrator

from orchestrators._policy import collect_once, ranked, require_verification_capacity, stress_regime, veto
from orchestrators.line_relief import LineReliefAgent


class VerifiedArbiter(Orchestrator):
    orchestrator_id = "r3"

    def act(self, obs: BaseObservation, reward: float, done: bool, ctx: Context) -> BaseAction:
        ctx.route(stress_regime(obs))
        proposals = collect_once(ctx)
        require_verification_capacity(ctx, proposals)
        passing = [proposal for proposal in proposals if ctx.verify(proposal) == "PASS"]
        if passing:
            return ctx.commit(ranked(passing)[0])
        return veto(ctx, proposals)


def build(env: Environment) -> tuple[Orchestrator, list[GridAgent[BaseObservation, BaseAction]]]:
    return VerifiedArbiter(), [LineReliefAgent(env.action_space), GreedyTopologyAgent(env.action_space)]
