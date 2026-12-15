"""R2: choose one of several proposals by confidence and stable agent order."""

from __future__ import annotations

from grid2op.Action import BaseAction
from grid2op.Environment import Environment
from grid2op.Observation import BaseObservation

from grid_ensemble.agents.do_nothing import DoNothingAgent
from grid_ensemble.agents.greedy_topology import GreedyTopologyAgent
from grid_ensemble.contract import GridAgent
from grid_ensemble.control import Context, Orchestrator

from orchestrators._policy import collect_once, ranked, stress_regime, veto


class ConfidenceArbiter(Orchestrator):
    orchestrator_id = "r2"

    def act(self, obs: BaseObservation, reward: float, done: bool, ctx: Context) -> BaseAction:
        ctx.route(stress_regime(obs))
        winner = ranked(collect_once(ctx))[0]
        if ctx.verify(winner) == "PASS":
            return ctx.commit(winner)
        return veto(ctx, [winner])


def build(env: Environment) -> tuple[Orchestrator, list[GridAgent[BaseObservation, BaseAction]]]:
    return ConfidenceArbiter(), [GreedyTopologyAgent(env.action_space), DoNothingAgent()]
