from grid2op.Action import BaseAction
from grid2op.Environment import Environment
from grid2op.Observation import BaseObservation

from grid_ensemble.agents.do_nothing import DoNothingAgent
from grid_ensemble.agents.greedy_topology import GreedyTopologyAgent
from grid_ensemble.control import Context, Orchestrator
from grid_ensemble.rungs import Agents


class RegimeRouter(Orchestrator):
    """R1: ask just one agent to act in the observed regime."""

    orchestrator_id: str = "R1"

    def act(self, obs: BaseObservation, reward: float, done: bool, ctx: Context) -> BaseAction:
        rho = float(obs.rho.max())
        if not obs.line_status.all() or rho > 0.99:
            regime, index = "n-1", 0
        elif rho > 0.9:
            regime, index = "danger", 1
        else:
            regime, index = "safe", 1
        ctx.route(regime)
        agents = ctx.agents[:]
        ctx.agents[:] = [agents[index]]
        try:
            proposal, = ctx.collect(ctx.step)
        finally:
            ctx.agents[:] = agents
        return ctx.commit(proposal)


def build(env: Environment) -> tuple[Orchestrator, Agents]:
    return RegimeRouter(), [DoNothingAgent(), GreedyTopologyAgent(env.action_space)]
