"""A `Proposal` exists only through `@emitting`; `GridAgent` refuses every other path."""

import pytest
from pydantic import ValidationError

from grid_ensemble.contract import (
    Emitter,
    GridAgent,
    Proposal,
    ProposalForged,
    emitting,
)
from grid_ensemble.contract.agent import action_digest
from tests.contract.conftest import MINTED_FIELDS, Honest

FORGED = {
    "agent_id": "greedy", "action": 2, "regime": "stressed",
    "proposal_id": "p1", "action_digest": "d1",
}



def test_class_refused_when_propose_is_undecorated() -> None:
    with pytest.raises(TypeError, match="emitting"):

        class Undecorated(Honest):
            def propose(self, obs: int, base_action: int, reward: float, emit: Emitter[int]) -> None:
                emit(1, "stressed")


def test_class_refused_when_propose_is_missing() -> None:
    with pytest.raises(TypeError, match="emitting"):

        class Silent(Honest):
            propose = GridAgent.propose


def test_class_refused_when_agent_id_is_missing() -> None:
    with pytest.raises(TypeError, match="agent_id"):
        type("Nameless", (GridAgent,), {})


def test_class_accepted_when_propose_is_emitting(honest: Honest) -> None:
    assert honest.agent_id == "honest"


def test_hand_built_proposal_refused_when_called_directly() -> None:
    with pytest.raises(ProposalForged):
        Proposal[int](agent_id="greedy", action=2, regime="stressed", proposal_id="p1", action_digest="d1")


def test_hand_built_proposal_refused_when_validated() -> None:
    with pytest.raises(ProposalForged):
        Proposal[int].model_validate(FORGED)
    with pytest.raises(ProposalForged):
        Proposal[int].model_validate_json(
            '{"agent_id":"g","action":2,"regime":"stressed","proposal_id":"p1","action_digest":"d1"}'
        )


def test_hand_built_proposal_refused_when_constructed_or_copied(minted: Proposal[int]) -> None:
    with pytest.raises(ProposalForged):
        Proposal[int].model_construct(_fields_set=None, **FORGED)
    with pytest.raises(ProposalForged):
        minted.model_copy(update={"action": 99})


def test_returned_proposal_refused_when_propose_returns_instead_of_emitting() -> None:
    class Returns(Honest):
        @emitting
        def propose(self, obs: int, base_action: int, reward: float, emit: Emitter[int]) -> None:
            return Proposal[int](
                agent_id="greedy", action=2, regime="stressed", proposal_id="p1", action_digest="d1"
            )

    with pytest.raises(ProposalForged):
        Returns().propose(0, 0, 0.0, lambda proposal: None)


def test_return_value_refused_when_propose_returns_anything() -> None:
    class Leaky(Honest):
        @emitting
        def propose(self, obs: int, base_action: int, reward: float, emit: Emitter[int]) -> None:
            return 5

    with pytest.raises(TypeError, match="emit"):
        Leaky().propose(0, 0, 0.0, lambda proposal: None)


def test_minted_proposal_stamped_with_agent_when_emitted(minted: Proposal[int]) -> None:
    assert minted.model_dump() == {
        **MINTED_FIELDS,
        "proposal_id": minted.proposal_id,
        "action_digest": action_digest(12),
    }


def test_proposal_refused_when_reassigned(minted: Proposal[int]) -> None:
    with pytest.raises(ValidationError):
        minted.action = 99
