"""R4: replace rejected first choices with verified recovery proposals."""

from __future__ import annotations

from grid2op.Action import BaseAction
from grid2op.Environment import Environment
from grid2op.Observation import BaseObservation

from grid_ensemble.contract import Fallback, GridAgent, Proposal
from grid_ensemble.control import Context, Orchestrator

from orchestrators._policy import collect_once, ranked, require_verification_capacity, stress_regime, veto
from orchestrators.line_relief import LineReliefAgent
from grid_ensemble.agents.greedy_topology import GreedyTopologyAgent
from orchestrators.ljn_battery import BatteryLJNAgent


class RecoveryArbiter(Orchestrator):
    orchestrator_id = "r4"

    def act(self, obs: BaseObservation, reward: float, done: bool, ctx: Context) -> BaseAction:
        ctx.route(stress_regime(obs))
        proposals = ranked(collect_once(ctx))
        require_verification_capacity(ctx, proposals)
        rejected: list[Proposal[BaseAction]] = []
        for proposal in proposals:
            if ctx.verify(proposal) == "REJECT":
                rejected.append(proposal)
                continue
            if rejected:
                ctx._controller.record(Fallback(
                    kind="fallback", step=ctx.step,
                    from_agent=proposals[0].agent_id, to_agent=proposal.agent_id,
                    reason="preferred proposal rejected; switch to a verified alternative",
                    action_digest=proposal.action_digest,
                ))
            return ctx.commit(proposal)
        return veto(ctx, rejected)


def build(env: Environment) -> tuple[Orchestrator, list[GridAgent[BaseObservation, BaseAction]]]:
    # Fallback order: simulated greedy topology, LJN, then line relief; emergency veto last.
    return RecoveryArbiter(), [
        GreedyTopologyAgent(env.action_space), BatteryLJNAgent(env),
        LineReliefAgent(env.action_space),
    ]
