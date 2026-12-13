"""The seam stand-in must produce files a real collector accepts."""

import json
import os
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest

from grid_ensemble.observability.models import parse_trace

STARTER = Path(__file__).resolve().parents[2]
SEAM_DIR = STARTER / "grid_ensemble" / "observability" / "seam_artifact"


@pytest.fixture(scope="module")
def seam_run(tmp_path_factory: pytest.TempPathFactory) -> Iterator[None]:
    # The generator appends to the trace; start clean so real artifacts copied by
    # `make check` cannot leak into this test of the stand-in.
    (SEAM_DIR / "trace.jsonl").unlink(missing_ok=True)
    environment = {**os.environ, "COLLECTOR_STATE_DIR": str(tmp_path_factory.mktemp("state"))}
    completed = subprocess.run(
        [sys.executable, "-m", "grid_ensemble.observability.make_seam_artifact"],
        cwd=STARTER,
        env=environment,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert completed.returncode == 0, completed.stderr
    yield


def test_seam_artifact_script_succeeds(seam_run: None) -> None:
    assert (SEAM_DIR / "trace.jsonl").exists()
    assert (SEAM_DIR / "result.json").exists()


def test_seam_artifact_holds_a_twenty_step_trace_with_one_fallback(seam_run: None) -> None:
    events = parse_trace((SEAM_DIR / "trace.jsonl").read_bytes())
    kinds = [event.kind for event in events]
    assert sorted({event.step for event in events}) == list(range(1, 21))
    assert kinds.count("commit") == 20
    assert kinds.count("fallback") == 1
    fallback = next(event for event in events if event.kind == "fallback")
    rejected = [
        event
        for event in events
        if event.step == fallback.step and event.kind == "verify" and event.verdict == "REJECT"
    ]
    assert rejected
    assert kinds.index("fallback") > kinds.index("verify")


def test_seam_artifact_result_has_a_prediction_digest(seam_run: None) -> None:
    result = json.loads((SEAM_DIR / "result.json").read_text(encoding="utf-8"))
    assert isinstance(result["prediction_digest"], str)
    assert len(result["prediction_digest"]) == 64
