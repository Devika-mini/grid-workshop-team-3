"""The manifest digest is a pure function of the battery's bytes, so two builds agree."""

from pathlib import Path

import pytest

from grid_ensemble.battery.build_battery import (
    Selection,
    build,
    manifest_digest,
    read_selection,
)
from grid_ensemble.battery.paths import BATTERY_ROOT, SOURCE_DATA_VARIABLE, natural_key


def test_selection_is_three_disjoint_from_twelve() -> None:
    selection = read_selection()
    assert len(selection.dev) == 3
    assert len(selection.full) == 12
    assert set(selection.dev).isdisjoint(selection.full)
    assert selection.dev == sorted(selection.dev, key=natural_key)
    assert selection.full == sorted(selection.full, key=natural_key)


def test_manifest_digest_is_stable_across_two_builds(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(SOURCE_DATA_VARIABLE, str(BATTERY_ROOT))
    scenario = read_selection().dev[0]
    selection = Selection(skip_first=0, dev=[scenario], full=[])
    first, second = tmp_path / "first", tmp_path / "second"
    _ = build(selection, first)
    _ = build(selection, second)
    assert manifest_digest(first) == manifest_digest(second)
