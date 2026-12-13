"""Open the battery and the source dataset; `grid_ensemble/env.py` opens only the bundled copy."""

import os
from typing import Final

from grid2op import make
from grid2op.Environment import Environment
from lightsim2grid import LightSimBackend

from grid_ensemble.battery.paths import BATTERY_ROOT, CHRONICS, BatteryError, source_data_root


CHRONICS_PATH: Final = os.path.join(BATTERY_ROOT, CHRONICS)


def make_battery_env() -> Environment:
    """Open `starter/data/battery`; the caller owns the environment."""
    if not os.path.isdir(CHRONICS_PATH):
        raise BatteryError("data/battery is missing; run python -m grid_ensemble.battery.build_battery")
    return make(BATTERY_ROOT, backend=LightSimBackend(), chronics_path=CHRONICS_PATH)


def make_source_env() -> Environment:
    """Open the dataset named by `GRID_ENSEMBLE_SOURCE_DATA`; the caller owns the environment."""
    return make(source_data_root(), backend=LightSimBackend())
