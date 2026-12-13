"""Shared fixtures: a lawfully emitting agent and one proposal it minted."""

from collections.abc import Callable

import pytest

from grid_ensemble.contract import Emitter, GridAgent, Proposal, ProposalSink, emitting

MINTED_FIELDS: dict[str, object] = {
    "agent_id": "honest",
    "action": 12,
    "regime": "stressed",
    "confidence": 0.7,
    "rationale": "r",
}


class Honest(GridAgent[int, int]):
    agent_id = "honest"

    @emitting
    def propose(self, obs: int, base_action: int, reward: float, emit: Emitter[int]) -> None:
        emit(obs + base_action, "stressed", confidence=0.7, rationale="r")


@pytest.fixture
def honest() -> Honest:
    return Honest()


@pytest.fixture
def sink() -> tuple[ProposalSink[int], Callable[[], list[Proposal[int]]]]:
    """A controller-side sink, and a reader for what it has received."""
    received: list[Proposal[int]] = []
    return received.append, lambda: received


@pytest.fixture
def minted(honest: Honest, sink: tuple[ProposalSink[int], Callable[[], list[Proposal[int]]]]) -> Proposal[int]:
    """A legitimately minted proposal, with the fields in MINTED_FIELDS."""
    honest.propose(2, 10, 0.5, sink[0])
    return sink[1]()[0]
