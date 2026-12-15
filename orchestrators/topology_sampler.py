"""Naive topology proposers: each offers a seeded-random candidate with a self-assigned confidence.

Confidence reflects the proposer's rank, not the action's quality: these agents exist to show
that a one-step verify PASS does not make an arbitrary change a good one.
"""

from __future__ import annotations

from random import Random

from grid2op.Action import ActionSpace, BaseAction
from grid2op.Observation import BaseObservation

from grid_ensemble.agents.greedy_topology import _candidates
from grid_ensemble.agents.regime import regime_for
from grid_ensemble.contract import Emitter, GridAgent, emitting


class TopologySamplerAgent(GridAgent[BaseObservation, BaseAction]):
    agent_id = "topology_sampler"
    """Propose a seeded-random unsimulated topology candidate; confidence reflects rank, not quality."""

    def __init__(self, action_space: ActionSpace, rank: int, pool_size: int) -> None:
        self.agent_id = f"topology_sampler_{rank}"
        self.action_space = action_space
        self.rank = rank
        self.pool_size = pool_size
        self.rng = Random(rank)

    @emitting
    def propose(
        self, obs: BaseObservation, base_action: BaseAction, reward: float,
        emit: Emitter[BaseAction],
    ) -> None:
        candidates = _candidates(self.action_space, obs)
        if candidates:
            emit(self.rng.choice(candidates), regime_for(obs), confidence=1 - self.rank / self.pool_size)


def sampler_pool(action_space: ActionSpace, size: int = 4) -> list[TopologySamplerAgent]:
    return [TopologySamplerAgent(action_space, rank, size) for rank in range(size)]
