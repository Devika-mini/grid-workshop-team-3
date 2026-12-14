from grid2op.Action import ActionSpace, BaseAction
from grid2op.Environment import Environment
from grid2op.Observation import BaseObservation

from grid_ensemble.agents.do_nothing import DoNothingAgent
from grid_ensemble.agents.greedy_topology import GreedyTopologyAgent
from grid_ensemble.contract.agent import Emitter, GridAgent, emitting
from grid_ensemble.rungs import Agents


class ConfidentGreedy(GridAgent[BaseObservation, BaseAction]):
    """A teaching confidence score, not a calibrated probability."""

    agent_id: str = "greedy_topology"

    def __new__(cls, action_space: ActionSpace) -> "ConfidentGreedy":
        return super().__new__(cls)

    def __init__(self, action_space: ActionSpace) -> None:
        self.greedy: GreedyTopologyAgent = GreedyTopologyAgent(action_space)

    @emitting
    def propose(self, obs: BaseObservation, base_action: BaseAction, reward: float,
                emit: Emitter[BaseAction]) -> None:
        self.greedy.propose(obs, base_action, reward,
                            lambda proposal: emit(proposal.action, proposal.regime, confidence=0.8))


def candidates(env: Environment) -> Agents:
    return [ConfidentGreedy(env.action_space), DoNothingAgent()]
