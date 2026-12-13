"""A prediction is written once, and a result must agree with it."""

from pathlib import Path

import pytest

from grid_ensemble.eval.predictions import (
    PredictionError,
    check_prediction,
    prediction_digest,
    write_prediction,
)

TEAM = "test-team"


def _write(path: Path) -> dict[str, object]:
    return write_prediction(
        path, TEAM, "r1", "dev", predicted_mean=12.5, predicted_worst=-3.0, note="test"
    )


def test_write_prediction_refuses_to_overwrite(tmp_path: Path) -> None:
    path = tmp_path / "prediction.json"
    _ = _write(path)
    with pytest.raises(PredictionError):
        _ = _write(path)


def test_check_prediction_accepts_agreement(tmp_path: Path) -> None:
    path = tmp_path / "prediction.json"
    prediction = _write(path)
    result = {
        "prediction_digest": prediction_digest(path),
        "created_at": prediction["created_at"],
    }
    assert check_prediction(path, result) == []


def test_check_prediction_catches_a_wrong_digest(tmp_path: Path) -> None:
    path = tmp_path / "prediction.json"
    prediction = _write(path)
    result = {"prediction_digest": "0" * 64, "created_at": prediction["created_at"]}
    assert check_prediction(path, result)


def test_check_prediction_catches_an_earlier_timestamp(tmp_path: Path) -> None:
    path = tmp_path / "prediction.json"
    _ = _write(path)
    result = {
        "prediction_digest": prediction_digest(path),
        "created_at": "2000-01-01T00:00:00Z",
    }
    violations = check_prediction(path, result)
    assert any("earlier" in violation for violation in violations)
