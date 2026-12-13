"""Baseline agent that proposes the caller's do-nothing action."""

from grid2op.Action import BaseAction
from grid2op.Observation import BaseObservation

from grid_ensemble.agents.regime import regime_for
from grid_ensemble.contract.agent import Emitter, GridAgent, emitting


class DoNothingAgent(GridAgent[BaseObservation, BaseAction]):
    """Offer the base action unchanged."""

    agent_id: str = "do_nothing"

    @emitting
    def propose(
        self, obs: BaseObservation, base_action: BaseAction, reward: float,
        emit: Emitter[BaseAction],
    ) -> None:
        emit(base_action, regime_for(obs))
