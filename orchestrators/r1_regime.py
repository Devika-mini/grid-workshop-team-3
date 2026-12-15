"""R1: ask only the agent selected by the observed stress regime."""

from __future__ import annotations

from grid2op.Action import BaseAction
from grid2op.Environment import Environment
from grid2op.Observation import BaseObservation

from grid_ensemble.agents.do_nothing import DoNothingAgent
from grid_ensemble.contract import GridAgent
from grid_ensemble.control import Context, Orchestrator
from grid_ensemble.control.errors import ControlError

from orchestrators._policy import collect_once, stress_regime, veto
from orchestrators.ljn_battery import BatteryLJNAgent


class RegimeRouter(Orchestrator):
    orchestrator_id = "r1"

    def act(self, obs: BaseObservation, reward: float, done: bool, ctx: Context) -> BaseAction:
        regime = stress_regime(obs)
        ctx.route(regime)
        chosen = "do_nothing" if regime == "safe" else "ljn_heuristic"
        agents = ctx.agents[:]
        try:
            ctx.agents[:] = [agent for agent in agents if agent.agent_id == chosen]
            if len(ctx.agents) != 1:
                raise ControlError(f"expected exactly one {chosen} agent")
            proposals = collect_once(ctx)
        finally:
            ctx.agents[:] = agents
        proposal = proposals[0]
        if ctx.verify(proposal) == "PASS":
            return ctx.commit(proposal)
        return veto(ctx, proposals)


def build(env: Environment) -> tuple[Orchestrator, list[GridAgent[BaseObservation, BaseAction]]]:
    return RegimeRouter(), [DoNothingAgent(), BatteryLJNAgent(env)]
