"""Shared regime labels for the baseline agents."""

from typing import Protocol

import numpy as np
from numpy.typing import NDArray


class RegimeObservation(Protocol):
    """The two observation fields needed to label a regime."""

    @property
    def line_status(self) -> NDArray[np.bool_]: ...

    @property
    def rho(self) -> NDArray[np.float32 | np.float64]: ...


def regime_for(obs: RegimeObservation) -> str:
    """Prioritize disconnected lines over high line loading."""
    if not obs.line_status.all():
        return "n-1"
    if obs.rho.max() > 0.99:
        return "danger"
    return "safe"
