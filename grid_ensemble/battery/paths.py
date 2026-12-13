"""Where the battery and the source dataset live."""

import os
import re
from pathlib import Path
from typing import Final

_PACKAGE_DIR: Final = Path(__file__).resolve().parent
BATTERY_ROOT: Final = str(_PACKAGE_DIR.parents[1] / "data" / "battery")
SCENARIOS_TOML: Final = str(_PACKAGE_DIR / "scenarios.toml")
SOURCE_DATA_VARIABLE: Final = "GRID_ENSEMBLE_SOURCE_DATA"
CHRONICS: Final = "chronics"
MANIFEST_NAME: Final = "manifest.json"
_ID: Final = re.compile(r"(?P<date>\d{4}-\d{2}-\d{2})_(?P<index>\d+)")


class BatteryError(RuntimeError):
    """The battery cannot be built or read."""


def source_data_root() -> str:
    """The unpacked official dataset; it is never hard-coded in the package."""
    path = os.environ.get(SOURCE_DATA_VARIABLE, "")
    if not path:
        raise BatteryError(f"Set {SOURCE_DATA_VARIABLE} to the unpacked l2rpn_idf_2023 dataset.")
    if not os.path.isdir(os.path.join(path, CHRONICS)):
        raise BatteryError(f"{SOURCE_DATA_VARIABLE}={path!r} has no {CHRONICS}/ directory")
    return path


def natural_key(scenario_id: str) -> tuple[str, int]:
    """Sort `2035-01-01_10` after `2035-01-01_9`."""
    matched = _ID.fullmatch(scenario_id)
    if matched is None:
        raise BatteryError(f"Not a scenario id: {scenario_id!r}")
    return matched["date"], int(matched["index"])
