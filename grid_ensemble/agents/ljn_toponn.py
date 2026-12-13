"""The vendored LJN agent with its PPO-ranked topology search as a `GridAgent`."""

from grid2op.Action import BaseAction
from grid2op.Environment import Environment
from grid2op.Observation import BaseObservation

from grid_ensemble.agents.ljn.LJNAgent import LJNAgentTopoNN
from grid_ensemble.agents.ljn.make_agent import make_agent_topoNN
from grid_ensemble.agents.ljn_heuristic import LJN_PATH
from grid_ensemble.agents.regime import regime_for
from grid_ensemble.contract.agent import Emitter, GridAgent, emitting


class LJNTopoNNAgent(GridAgent[BaseObservation, BaseAction]):
    """Offer whatever the LJN agent driven by `models/RL_training_PPO.zip` returns."""

    agent_id: str = "ljn_toponn"
    _ljn: LJNAgentTopoNN

    def __new__(cls, env: Environment) -> "LJNTopoNNAgent":
        """Match `__init__` so static checkers see one constructor shape."""
        return super().__new__(cls)

    def __init__(self, env: Environment) -> None:
        self._ljn = make_agent_topoNN(env, str(LJN_PATH))

    @emitting
    def propose(
        self, obs: BaseObservation, base_action: BaseAction, reward: float,
        emit: Emitter[BaseAction],
    ) -> None:
        emit(self._ljn.act(obs, reward, False), regime_for(obs))
