"""The vendored LJN heuristic agent (L2RPN Ile-de-France 2023 winner) as a `GridAgent`."""

from pathlib import Path
from typing import Final

from grid2op.Action import BaseAction
from grid2op.Environment import Environment
from grid2op.Observation import BaseObservation

from grid_ensemble.agents.ljn.LJNAgent import LJNAgent
from grid_ensemble.agents.ljn.make_agent import make_agent_challenge
from grid_ensemble.agents.regime import regime_for
from grid_ensemble.contract.agent import Emitter, GridAgent, emitting

LJN_PATH: Final = Path(__file__).resolve().parent / "ljn"


class LJNHeuristicAgent(GridAgent[BaseObservation, BaseAction]):
    """Offer whatever the LJN heuristic agent's `act` returns."""

    agent_id: str = "ljn_heuristic"
    _ljn: LJNAgent

    def __new__(cls, env: Environment) -> "LJNHeuristicAgent":
        """Match `__init__` so static checkers see one constructor shape."""
        return super().__new__(cls)

    def __init__(self, env: Environment) -> None:
        self._ljn = make_agent_challenge(env, str(LJN_PATH))

    @emitting
    def propose(
        self, obs: BaseObservation, base_action: BaseAction, reward: float,
        emit: Emitter[BaseAction],
    ) -> None:
        emit(self._ljn.act(obs, reward, False), regime_for(obs))
