"""The rung R0 path: one agent, proposed, verified, committed or replaced by a do-nothing commit."""

from typing import Final, final

from grid2op.Action import BaseAction
from grid2op.Observation import BaseObservation

from grid_ensemble.agents.do_nothing import DoNothingAgent
from grid_ensemble.agents.regime import regime_for
from grid_ensemble.control.context import Context
from grid_ensemble.control.errors import ControlError
from grid_ensemble.control.orchestrator import Orchestrator

FALLBACK_AGENT: Final = "do_nothing"


@final
class SingleAgentRunner(Orchestrator):
    """Run the one agent the controller was given. It routes nothing and arbitrates nothing."""

    orchestrator_id: str = "single"

    def act(self, obs: BaseObservation, reward: float, done: bool, ctx: Context) -> BaseAction:
        """Commit the agent's proposal when the simulation passes it; otherwise do nothing."""
        _ = ctx.route(regime_for(obs))
        proposals = ctx.collect(ctx.step)
        if len(proposals) != 1:
            raise ControlError(f"step {ctx.step}: one agent must emit exactly one proposal, got {len(proposals)}")
        proposal = proposals[0]
        verdict = ctx.verify(proposal)
        if verdict == "PASS":
            return ctx.commit(proposal)
        return ctx.fallback(FALLBACK_AGENT, f"simulate {verdict}")


def reference_run(orchestrator: Orchestrator, agents: list[object]) -> bool:
    """True when the run is itself the do-nothing reference: R0 with the do-nothing agent."""
    return isinstance(orchestrator, SingleAgentRunner) and len(agents) == 1 and isinstance(agents[0], DoNothingAgent)
