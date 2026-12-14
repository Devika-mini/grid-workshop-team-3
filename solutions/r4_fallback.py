from grid2op.Action import BaseAction
from grid2op.Environment import Environment
from grid2op.Observation import BaseObservation

from grid_ensemble.agents.regime import regime_for
from grid_ensemble.contract import Fallback
from grid_ensemble.control import Context, Orchestrator
from grid_ensemble.rungs import Agents
from solutions.reference_agents import candidates


class FallbackArbiter(Orchestrator):
    """R4: try the topology proposal first, then a verified do-nothing alternative."""

    orchestrator_id: str = "R4"

    def act(self, obs: BaseObservation, reward: float, done: bool, ctx: Context) -> BaseAction:
        ctx.route(regime_for(obs))
        topology, conservative = ctx.collect(ctx.step)
        if ctx.verify(topology) == "PASS":
            return ctx.commit(topology)
        if ctx.verify(conservative) == "PASS":
            ctx._controller.record(Fallback(kind="fallback", step=ctx.step,
                                            from_agent=topology.agent_id, to_agent=conservative.agent_id,
                                            reason="first proposal rejected by simulate"))
            return ctx.commit(conservative)
        return ctx.fallback("veto", "no feasible change; veto and do nothing")


def build(env: Environment) -> tuple[Orchestrator, Agents]:
    return FallbackArbiter(), candidates(env)
