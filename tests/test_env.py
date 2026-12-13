from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from time import perf_counter

import numpy as np
import pytest
from grid2op.Action import BaseAction
from grid2op.Environment import Environment
from grid2op.Observation import BaseObservation
from numpy.typing import NDArray

from grid_ensemble.agents.do_nothing import DoNothingAgent
from grid_ensemble.agents.greedy_topology import GreedyTopologyAgent
from grid_ensemble.agents.ljn_heuristic import LJNHeuristicAgent
from grid_ensemble.agents.ljn_toponn import LJNTopoNNAgent
from grid_ensemble.agents.regime import regime_for
from grid_ensemble.contract.agent import GridAgent
from grid_ensemble.contract.proposal import Proposal
from grid_ensemble.env import make_env


@dataclass(frozen=True, slots=True)
class ObservationStub:
    line_status: NDArray[np.bool_]
    rho: NDArray[np.float64]


@pytest.mark.parametrize(
    ("connected", "loadings", "expected"),
    [
        ([True, False], [1.10, 0.0], "n-1"),
        ([True, True], [0.50, 1.00], "danger"),
        ([True, True], [0.50, 0.99], "safe"),
    ],
)
def test_regime_for(connected: list[bool], loadings: list[float], expected: str) -> None:
    obs = ObservationStub(np.array(connected, dtype=np.bool_), np.array(loadings))
    assert regime_for(obs) == expected


@pytest.fixture
def env() -> Iterator[Environment]:
    with make_env() as environment:
        yield environment


def test_environment_opens(env: Environment) -> None:
    obs = env.reset()
    assert Path(env.get_path_env()).name == "l2rpn_idf_2023"
    assert (obs.n_sub, obs.n_line) == (118, 186)


def test_do_nothing_agent_emits_one_proposal(env: Environment) -> None:
    agent = DoNothingAgent()
    proposals: list[Proposal[BaseAction]] = []
    result = agent.propose(env.reset(), env.action_space(), 0.0, proposals.append)
    assert result is None
    (proposal,) = proposals
    assert proposal.agent_id == type(agent).agent_id


def test_greedy_topology_agent_emits_one_proposal(env: Environment) -> None:
    agent = GreedyTopologyAgent(env.action_space)
    proposals: list[Proposal[BaseAction]] = []
    obs = env.reset()
    started = perf_counter()
    result = agent.propose(obs, env.action_space(), 0.0, proposals.append)
    elapsed = perf_counter() - started
    assert result is None
    (proposal,) = proposals
    assert proposal.agent_id == type(agent).agent_id
    assert elapsed < 1.0


def test_ljn_heuristic_agent_emits_one_proposal(env: Environment) -> None:
    agent = LJNHeuristicAgent(env)
    proposals: list[Proposal[BaseAction]] = []
    obs = env.reset()
    started = perf_counter()
    result = agent.propose(obs, env.action_space(), 0.0, proposals.append)
    first_elapsed = perf_counter() - started
    assert result is None
    (first,) = proposals
    assert first.agent_id == type(agent).agent_id
    assert first_elapsed < 10.0
    obs, reward, done, _ = env.step(first.action)
    assert not done
    proposals = []
    started = perf_counter()
    result = agent.propose(obs, env.action_space(), reward, proposals.append)
    second_elapsed = perf_counter() - started
    assert result is None
    (second,) = proposals
    assert second.agent_id == type(agent).agent_id
    assert second_elapsed < 2.0


def test_every_shipped_baseline_reports_its_class_agent_id(env: Environment) -> None:
    agents: list[GridAgent[BaseObservation, BaseAction]] = [
        DoNothingAgent(),
        GreedyTopologyAgent(env.action_space),
        LJNHeuristicAgent(env),
        LJNTopoNNAgent(env),
    ]
    obs = env.reset()
    for agent in agents:
        proposals: list[Proposal[BaseAction]] = []
        result = agent.propose(obs, env.action_space(), 0.0, proposals.append)
        assert result is None
        (proposal,) = proposals
        assert proposal.agent_id == type(agent).agent_id
