"""R1 reference: route each step to one shipped agent by grid stress.

Reference implementation for teams. To use it as your R1 answer, copy this
file to ``orchestrators/r1_regime.py`` (the module the R1 check loads) and run
``make rung R1`` — or read it and write your own.

Regime rules from tasks/core/R1.md, applied in order (rho = the fraction of a
power line's loading limit in use; take the maximum across lines):

==============================  ==========
Observation                     Trace regime
==============================  ==========
any disconnected line, or       ``n-1``
maximum rho above 0.99
otherwise, maximum rho > 0.90   ``danger``
otherwise                       ``safe``
==============================  ==========

What the R1 check (grid_ensemble/rungs.py, ``_check_routes``) requires of every
step, and how this module meets it:

* exactly one ``route`` event whose regime follows the table above and whose
  ``rho_max`` is the observed maximum — recorded by ``ctx.route(...)``;
* exactly one ``propose`` from the *selected* agent only, and a commit of that
  same proposal — so ``ctx.agents`` is limited to the chosen agent for
  ``ctx.collect`` and restored afterwards;
* the committed action must be the verified one: ``ctx.verify`` then
  ``ctx.commit`` (or ``ctx.fallback`` when the simulation rejects).
"""

from collections.abc import Sequence

from grid2op.Action import BaseAction
from grid2op.Environment import Environment
from grid2op.Observation import BaseObservation

from grid_ensemble.agents.do_nothing import DoNothingAgent
from grid_ensemble.agents.greedy_topology import GreedyTopologyAgent
from grid_ensemble.contract import GridAgent
from grid_ensemble.control import Context, Orchestrator

Agents = Sequence[GridAgent[BaseObservation, BaseAction]]


def regime_for(obs: BaseObservation) -> str:
    """Map one observation to a regime with the brief's ordered rules."""
    rho_max = float(obs.rho.max())
    if not obs.line_status.all() or rho_max > 0.99:
        return "n-1"
    if rho_max > 0.90:
        return "danger"
    return "safe"


class ReferenceRegimeRouter(Orchestrator):
    """Route a step to the one agent chosen for the measured regime.

    The agents dict maps each regime label to the agent that acts there. At
    least two regimes must use different agents (R1 brief).
    """

    orchestrator_id: str = "reference_r1"

    def __init__(self, by_regime: dict[str, GridAgent[BaseObservation, BaseAction]]) -> None:
        self.by_regime = by_regime

    def act(
        self, obs: BaseObservation, reward: float, done: bool, ctx: Context
    ) -> BaseAction:
        # One route event per step; the context records rho_max itself.
        regime = regime_for(obs)
        ctx.route(regime)
        chosen = self.by_regime[regime]

        # Context.collect asks every agent in ctx.agents, so keep only the
        # chosen one for collection and restore the full list afterwards.
        everyone = list(ctx.agents)
        try:
            ctx.agents[:] = [chosen]
            proposals = ctx.collect(ctx.step)
        finally:
            ctx.agents[:] = everyone

        if len(proposals) != 1:
            raise RuntimeError(
                f"step {ctx.step}: expected one proposal from {chosen.agent_id}"
            )
        proposal = proposals[0]

        # Commit only a verified proposal; on REJECT fall back to the
        # do-nothing action recorded in the chosen agent's name.
        if ctx.verify(proposal) == "PASS":
            return ctx.commit(proposal)
        return ctx.fallback(chosen.agent_id, "simulate REJECT")


def build(env: Environment) -> tuple[Orchestrator, Agents]:
    """Build the router with one shipped agent per regime.

    Safe and n-1 use the do-nothing baseline; danger uses the greedy topology
    search, so two regimes use different agents. The environment initializes
    agents only; the harness owns stepping the episode.
    """
    safe = DoNothingAgent()
    action = GreedyTopologyAgent(env.action_space)
    agents: Agents = [safe, action]
    router = ReferenceRegimeRouter({"safe": safe, "danger": action, "n-1": safe})
    return router, agents
