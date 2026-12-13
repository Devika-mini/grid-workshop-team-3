"""`GridAgent`: the interface a student's agent implements, and `@emitting`, the only
code that mints a `Proposal`.

A student writes::

    class Greedy(GridAgent):
        agent_id = "greedy"

        @emitting
        def propose(self, obs, base_action, reward, emit):
            emit(pick_action(obs), "stressed", confidence=0.7)

`propose` must not return anything: an action reaches the controller only through
`emit`, which mints a `Proposal` stamped with the agent's id and hands it to the
controller's sink.
"""

import functools
from abc import ABC
from collections.abc import Callable
from hashlib import sha256

import numpy as np
from typing import Generic, Protocol, TypeAlias, TypeVar

from grid_ensemble.contract.proposal import Proposal, _mint

ActionT = TypeVar("ActionT")
ObsT = TypeVar("ObsT")
_NewAgentT = TypeVar("_NewAgentT", bound="_HasAgentId")


class Emitter(Protocol[ActionT]):
    """The `emit` callable a `propose` method receives."""

    def __call__(
        self,
        action: ActionT,
        regime: str,
        *,
        confidence: float | None = None,
        rationale: str | None = None,
    ) -> None: ...


class ProposalSink(Protocol[ActionT]):
    """Where the controller receives minted proposals."""

    def __call__(self, proposal: Proposal[ActionT], /) -> None: ...


AgentT = TypeVar("AgentT", bound="_HasAgentId")

UndecoratedPropose: TypeAlias = Callable[
    [AgentT, ObsT, ActionT, float, Emitter[ActionT]], None
]
WrappedPropose: TypeAlias = Callable[
    [AgentT, ObsT, ActionT, float, ProposalSink[ActionT]], None
]


class _HasAgentId(Protocol):
    @property
    def agent_id(self) -> str: ...


_EFFECT_ARRAYS: tuple[str, ...] = (
    "_set_line_status",
    "_switch_line_status",
    "_set_topo_vect",
    "_change_bus_vect",
    "_set_bus",
    "_redispatch",
    "_curtail",
    "_storage_power",
    "_curtail_storage",
)


def action_digest(action: object) -> str:
    """Hash the action's vector and the arrays that carry its effect.

    `to_vect()` can return a cached vector, so a vector-only digest would not
    notice a change made in place after the action was verified.
    """
    digest = sha256()
    to_vect: object = getattr(action, "to_vect", None)
    if callable(to_vect):
        digest.update(bytes(to_vect()))
    else:
        digest.update(repr(action).encode())
    for name in _EFFECT_ARRAYS:
        value = getattr(action, name, None)
        if value is None:
            continue
        array = np.ascontiguousarray(np.asarray(value))
        digest.update(f"{name}:{array.dtype}:{array.shape}".encode())
        digest.update(array.tobytes())
    return digest.hexdigest()


def emitting(
    propose: UndecoratedPropose[AgentT, ObsT, ActionT],
) -> WrappedPropose[AgentT, ObsT, ActionT]:
    """Mark a `propose` method as one that may emit proposals.

    Students write the method with an `emit` as its fourth parameter and decorate it;
    the controller calls the decorated method with its sink.
    """

    @functools.wraps(propose)
    def wrapped(
        self: AgentT,
        obs: ObsT,
        base_action: ActionT,
        reward: float,
        sink: ProposalSink[ActionT],
    ) -> None:
        def emit(
            action: ActionT,
            regime: str,
            *,
            confidence: float | None = None,
            rationale: str | None = None,
        ) -> None:
            sink(_mint(self.agent_id, action, regime, confidence, rationale, action_digest(action)))

        returned = propose(self, obs, base_action, reward, emit)
        if returned is not None:
            raise TypeError("propose must not return a proposal; pass the action to emit(...).")

    wrapped.__dict__["__emitting__"] = True  # marker read by GridAgent.__init_subclass__
    return wrapped


class GridAgent(ABC, Generic[ObsT, ActionT]):
    """Base class for every agent. A subclass defines `agent_id` and a `@emitting propose`.

    Both are enforced when the subclass is defined, so a half-written agent fails at
    import, not in the middle of an episode.
    """

    agent_id: str
    def propose(
        self: AgentT,
        obs: ObsT,
        base_action: ActionT,
        reward: float,
        sink: ProposalSink[ActionT],
        /,
    ) -> None:
        """Offer actions for `obs`; returns nothing. Call it positionally."""

    def __new__(cls: type[_NewAgentT], *_args: object, **_kwargs: object) -> _NewAgentT:
        if cls is GridAgent:
            raise TypeError("GridAgent is abstract; subclass it and define agent_id and propose")
        return object.__new__(cls)

    def __init_subclass__(cls, **kwargs: object) -> None:
        if not any("agent_id" in vars(base) for base in cls.__mro__):
            raise TypeError(f"{cls.__name__} must define agent_id")
        if "__emitting__" not in getattr(cls.propose, "__dict__", {}):
            raise TypeError(f"{cls.__name__}.propose must be decorated with @emitting")
        super().__init_subclass__(**kwargs)
