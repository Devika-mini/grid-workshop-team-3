from random import Random
from typing import Final

from grid2op.Action import ActionSpace, BaseAction
from grid2op.Environment import Environment
from grid2op.Observation import BaseObservation

from grid_ensemble.agents.greedy_topology import _candidates
from grid_ensemble.agents.regime import regime_for
from grid_ensemble.contract.agent import Emitter, GridAgent, emitting
from grid_ensemble.control import Context, Orchestrator
from grid_ensemble.rungs import Agents
from solutions.r2_propose_arbitrate import confidence

SAMPLE_SIZE: Final = 8


class CandidateSlot(GridAgent[BaseObservation, BaseAction]):
    agent_id: str = "candidate"

    def __new__(cls, slots: "CandidatePool", index: int) -> "CandidateSlot":
        return super().__new__(cls)

    def __init__(self, slots: "CandidatePool", index: int) -> None:
        self.agent_id = f"candidate-{index}"
        self.slots: CandidatePool = slots
        self.index: int = index

    @emitting
    def propose(self, obs: BaseObservation, base_action: BaseAction, reward: float,
                emit: Emitter[BaseAction]) -> None:
        if self.index < len(self.slots.actions):
            emit(self.slots.actions[self.index], regime_for(obs), confidence=1 - self.index / SAMPLE_SIZE)


class CandidatePool:
    def __init__(self, action_space: ActionSpace) -> None:
        self.space: ActionSpace = action_space
        self.rng: Random = Random(0)
        self.actions: list[BaseAction] = []


class VerifiedArbiter(Orchestrator):
    """R3: verify every proposal before choosing the highest-confidence feasible action."""

    orchestrator_id: str = "R3"

    def __init__(self, pool: CandidatePool) -> None:
        self.pool: CandidatePool = pool

    def act(self, obs: BaseObservation, reward: float, done: bool, ctx: Context) -> BaseAction:
        ctx.route(regime_for(obs))
        self.pool.actions = _candidates(self.pool.space, obs)
        self.pool.rng.shuffle(self.pool.actions)
        feasible = [proposal for proposal in ctx.collect(ctx.step) if ctx.verify(proposal) == "PASS"]
        if not feasible:
            return ctx.fallback("veto", "all proposals rejected; no policy action applied")
        return ctx.commit(max(feasible, key=confidence))


def build(env: Environment) -> tuple[Orchestrator, Agents]:
    pool = CandidatePool(env.action_space)
    return VerifiedArbiter(pool), [CandidateSlot(pool, index) for index in range(SAMPLE_SIZE)]
