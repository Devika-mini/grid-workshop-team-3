"""Copy the workshop battery from the official dataset into `starter/data/battery`.

    GRID_ENSEMBLE_SOURCE_DATA=<unpacked l2rpn_idf_2023> uv run python -m grid_ensemble.battery.build_battery

Without arguments it copies the scenarios listed in `scenarios.toml`. With
`--select` it rewrites `scenarios.toml` first: the source ids in natural order
(date, then numeric index), the first `skip_first` dropped, then 3 for `dev` and
the next 12 for `full`. Every run ends by writing `manifest.json`.
"""

import argparse
import json
import shutil
import sys
import tomllib
from collections.abc import Iterator
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from typing import Final

from grid_ensemble.battery.paths import (
    BATTERY_ROOT,
    CHRONICS,
    MANIFEST_NAME,
    SCENARIOS_TOML,
    BatteryError,
    natural_key,
    source_data_root,
)

TOP_LEVEL_FILES: Final = (
    "grid.json",
    "grid_layout.json",
    "params.json",
    "params_forecasts.json",
    "params_load.json",
    "params_loss.json",
    "params_opf.json",
    "params_res.json",
    "loads_charac.csv",
    "prods_charac.csv",
    "storage_units_charac.csv",
    "config.py",
    "difficulty_levels.json",
    "maintenance_meta.json",
    "scenario_params.json",
    "wind_extra_params.json",
    "chronix2grid_adddata_kwargs.json",
)


@dataclass(frozen=True)
class Selection:
    """Which scenarios the battery holds: `dev` first, then `full`."""

    skip_first: int
    dev: list[str]
    full: list[str]

    def all(self) -> list[str]:
        """Every battery scenario id, `dev` first."""
        return [*self.dev, *self.full]


def select_scenarios(source: Path, skip_first: int, dev_count: int, full_count: int) -> Selection:
    """The fixed selection: skip, then `dev`, then `full`, in natural order."""
    ids = sorted((entry.name for entry in (source / CHRONICS).iterdir() if entry.is_dir()), key=natural_key)
    kept = ids[skip_first:]
    return Selection(skip_first, kept[:dev_count], kept[dev_count : dev_count + full_count])


def _write_toml(selection: Selection) -> None:
    lines = [
        "# Scenario selection for the workshop battery. Written by `build_battery.py --select`.",
        "# Rule: the source ids in natural order (date, then numeric index), the first",
        "# `skip_first` dropped, then `dev`, then `full`. The two sets are disjoint.",
        "",
        f"skip_first = {selection.skip_first}",
    ]
    for name in ("dev", "full"):
        lines += ["", f"[{name}]", "scenarios = ["]
        lines += [f'    "{scenario_id}",' for scenario_id in getattr(selection, name)]
        lines += ["]", ""]
    _ = Path(SCENARIOS_TOML).write_text("\n".join(lines), encoding="utf-8")


def read_selection(toml: str | Path = SCENARIOS_TOML) -> Selection:
    """The selection recorded in the toml file."""
    with Path(toml).open("rb") as stream:
        data: dict[str, object] = tomllib.load(stream)
    sets: dict[str, list[str]] = {}
    for name in ("dev", "full"):
        table = data.get(name)
        if not isinstance(table, dict) or not isinstance(table.get("scenarios"), list):
            raise BatteryError(f"[{name}] with a scenarios list is missing from {toml}")
        sets[name] = [str(item) for item in table["scenarios"]]
    skip_first = data.get("skip_first", 0)
    if isinstance(skip_first, bool) or not isinstance(skip_first, int):
        raise BatteryError(f"skip_first must be an integer, got {skip_first!r}")
    return Selection(skip_first, sets["dev"], sets["full"])


def _files_under(directory: Path) -> Iterator[Path]:
    for path in sorted(directory.rglob("*")):
        if path.is_file() and "__pycache__" not in path.parts:
            yield path


def file_digest(path: Path) -> str:
    """The sha256 of one file's bytes."""
    with path.open("rb") as stream:
        return sha256(stream.read()).hexdigest()


def manifest(root: Path = Path(BATTERY_ROOT)) -> dict[str, object]:
    """The sorted scenario ids with the digest of every file, plus the grid files."""
    grid_files = {
        path.name: file_digest(path)
        for path in _files_under(root)
        if path.parent == root and path.name != MANIFEST_NAME
    }
    scenarios = [
        {"id": directory.name, "files": {str(path.relative_to(directory)): file_digest(path) for path in _files_under(directory)}}
        for directory in sorted((root / CHRONICS).iterdir(), key=lambda path: natural_key(path.name))
    ]
    return {"scenarios": scenarios, "grid_files": grid_files}


def manifest_digest(root: Path = Path(BATTERY_ROOT)) -> str:
    """The sha256 of the canonical JSON of `manifest(root)`."""
    return sha256(json.dumps(manifest(root), sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def build(selection: Selection, destination: Path) -> int:
    """Copy the grid files and the selected scenarios; return the number of bytes."""
    source = Path(source_data_root())
    _ = destination.mkdir(parents=True, exist_ok=True)
    for name in TOP_LEVEL_FILES:
        _ = shutil.copy2(source / name, destination / name)
    size = 0
    for scenario_id in selection.all():
        target = destination / CHRONICS / scenario_id
        shutil.copytree(source / CHRONICS / scenario_id, target, ignore=shutil.ignore_patterns("__pycache__"), dirs_exist_ok=True)
        size += sum(path.stat().st_size for path in target.rglob("*") if path.is_file())
    _ = (destination / MANIFEST_NAME).write_text(json.dumps(manifest(destination), indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return size + sum((destination / name).stat().st_size for name in TOP_LEVEL_FILES)


def _parse(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    _ = parser.add_argument("--select", action="store_true", help="rewrite scenarios.toml from the source dataset")
    _ = parser.add_argument("--dev", type=int, default=3)
    _ = parser.add_argument("--full", type=int, default=12)
    _ = parser.add_argument("--skip-first", type=int, default=40)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Build the battery into `data/battery`; print its size."""
    args = _parse(argv if argv is not None else sys.argv[1:])
    if args.select:
        _write_toml(select_scenarios(Path(source_data_root()), args.skip_first, args.dev, args.full))
    size = build(read_selection(), Path(BATTERY_ROOT))
    count = len(read_selection().all())
    print(f"battery: {count} scenarios, {size} bytes ({size / 1e6:.1f} MB), digest {manifest_digest()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
