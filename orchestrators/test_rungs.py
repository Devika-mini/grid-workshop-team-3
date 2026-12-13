from pathlib import Path

import pytest

from grid_ensemble.rungs import RUNGS, Rung, check_rung


@pytest.mark.parametrize("rung", RUNGS)
def test_rung(rung: Rung, tmp_path: Path) -> None:
    _ = check_rung(rung, tmp_path)
