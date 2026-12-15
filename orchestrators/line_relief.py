"""A simple line-switching policy to compare with topology search and recovery."""

from __future__ import annotations

import numpy as np
from grid2op.Action import ActionSpace, BaseAction
from grid2op.Observation import BaseObservation

from grid_ensemble.agents.regime import regime_for
from grid_ensemble.contract import Emitter, GridAgent, emitting


class LineReliefAgent(GridAgent[BaseObservation, BaseAction]):
    """Reconnect an available line, otherwise open the most loaded available line."""

    agent_id = "line_relief"

    def __init__(self, action_space: ActionSpace) -> None:
        self.action_space = action_space

    @emitting
    def propose(
        self, obs: BaseObservation, base_action: BaseAction, reward: float,
        emit: Emitter[BaseAction],
    ) -> None:
        available = obs.time_before_cooldown_line == 0
        reconnect = np.flatnonzero(~obs.line_status & available & (obs.time_next_maintenance != 1))
        loaded = np.flatnonzero(obs.line_status & available)
        action = base_action
        reason = "no line is available to switch"
        if reconnect.size:
            line = int(reconnect[0])
            action = self.action_space({"set_line_status": [(line, 1)]})
            reason = f"reconnect available line {line}"
        elif loaded.size:
            line = int(loaded[np.argmax(obs.rho[loaded])])
            action = self.action_space({"set_line_status": [(line, -1)]})
            reason = f"relieve most loaded available line {line}"
        emit(action, regime_for(obs), rationale=reason)
