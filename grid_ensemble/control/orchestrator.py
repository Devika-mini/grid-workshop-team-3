"""`Orchestrator`: the class a student's controller inherits."""

from abc import ABC, abstractmethod

from grid2op.Action import BaseAction
from grid2op.Observation import BaseObservation

from grid_ensemble.control.context import Context


class Orchestrator(ABC):
    """Base class of every orchestrator. A subclass defines `orchestrator_id` and `act`."""

    orchestrator_id: str

    @abstractmethod
    def act(
        self, obs: BaseObservation, reward: float, done: bool, ctx: Context
    ) -> BaseAction:
        """Return the action to apply for `obs`; the action must be the one `ctx` committed."""
