"""`Proposal`: what an agent offers for one step.

A `Proposal` cannot be built by hand. Every construction path pydantic offers
(`__init__`, `model_validate*`, `model_construct`) ends in `model_post_init`,
which refuses unless `_mint` opened the minting window. Only the `@emitting`
machinery in `agent.py` calls `_mint`. The remaining floor is deliberate abuse
(`object.__setattr__`, pickling, importing the private names), which Python
cannot close.
"""

from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Generic, NoReturn, TypeVar
from uuid import uuid4

from pydantic import BaseModel, ConfigDict

ActionT = TypeVar("ActionT")

_minting: ContextVar[bool] = ContextVar("grid_ensemble_proposal_minting", default=False)


class ProposalForged(Exception):
    """Raised when code tries to build a `Proposal` outside the emitting machinery."""


class Proposal(BaseModel, Generic[ActionT]):
    """One agent's offer for the current step, minted by `GridAgent`'s `emit`."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    agent_id: str
    action: ActionT
    regime: str
    confidence: float | None = None
    rationale: str | None = None
    proposal_id: str
    action_digest: str

    def model_post_init(self, __context: object) -> None:
        if not _minting.get():
            raise ProposalForged(
                "Proposal is minted only through the `emit` callable that a "
                "GridAgent.propose receives; call emit(action, regime, ...) instead."
            )

    def model_copy(
        self,
        *,
        update: Mapping[str, object] | None = None,
        deep: bool = False,
    ) -> NoReturn:
        raise ProposalForged("Proposal is immutable and is never copied; emit a new one.")


@contextmanager
def _mint_window() -> Iterator[None]:
    token = _minting.set(True)
    try:
        yield
    finally:
        _minting.reset(token)


def _mint(
    agent_id: str,
    action: ActionT,
    regime: str,
    confidence: float | None,
    rationale: str | None,
    action_digest: str,
) -> Proposal[ActionT]:
    """The one constructor of `Proposal`. Package-private: `agent.py` is its only caller."""
    with _mint_window():
        return Proposal(
            agent_id=agent_id,
            action=action,
            regime=regime,
            confidence=confidence,
            rationale=rationale,
            proposal_id=uuid4().hex,
            action_digest=action_digest,
        )
