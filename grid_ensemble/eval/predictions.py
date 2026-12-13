"""Predictions are written before a run and never overwritten; a result must agree with its prediction."""

import json
from collections.abc import Mapping
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path
from typing import Final

from grid_ensemble.battery.build_battery import manifest_digest

TIME_FORMAT: Final = "%Y-%m-%dT%H:%M:%SZ"


class PredictionError(RuntimeError):
    """A prediction file exists already, or cannot be read."""


def utc_now() -> str:
    """The current UTC time, to the second."""
    return datetime.now(UTC).strftime(TIME_FORMAT)


def write_prediction(
    path: str | Path,
    team: str,
    rung: str,
    battery: str,
    predicted_mean: float,
    predicted_worst: float,
    note: str,
) -> dict[str, object]:
    """Write the prediction as JSON; refuse to overwrite an existing file. Return what was written."""
    target = Path(path)
    if target.suffix != ".json":
        raise PredictionError(f"a prediction is a .json file, got {target.name}")
    payload: dict[str, object] = {
        "team": team,
        "rung": rung,
        "battery": battery,
        "predicted_mean": predicted_mean,
        "predicted_worst": predicted_worst,
        "note": note,
        "manifest_digest": manifest_digest(),
        "created_at": utc_now(),
    }
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        with target.open("x", encoding="utf-8") as stream:
            _ = stream.write(json.dumps(payload, indent=2) + "\n")
    except FileExistsError as error:
        raise PredictionError(f"prediction {target} exists already; predictions are never overwritten") from error
    return payload


def read_prediction(path: str | Path) -> dict[str, object]:
    """The prediction JSON as a dictionary."""
    target = Path(path)
    try:
        loaded: object = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise PredictionError(f"cannot read prediction {target}: {error}") from error
    if not isinstance(loaded, dict):
        raise PredictionError(f"prediction {target} is not a JSON object")
    return loaded


def prediction_digest(path: str | Path) -> str:
    """The sha256 of the prediction file's bytes."""
    return sha256(Path(path).read_bytes()).hexdigest()


def check_prediction(path: str | Path, result: Mapping[str, object]) -> list[str]:
    """One message per disagreement between the result and its prediction file."""
    prediction = read_prediction(path)
    violations: list[str] = []
    if result.get("prediction_digest") != prediction_digest(path):
        violations.append(f"result prediction_digest {result.get('prediction_digest')!r} is not the digest of {path}")
    created = result.get("created_at")
    made = prediction.get("created_at")
    if not isinstance(created, str) or not isinstance(made, str):
        violations.append("created_at must be an ISO string in both the result and the prediction")
    elif created < made:
        violations.append(f"result created_at {created} is earlier than the prediction {made}")
    return violations
