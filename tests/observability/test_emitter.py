from pathlib import Path

import pytest
from pydantic import ValidationError

from grid_ensemble.contract import Route
from grid_ensemble.observability.emitter import TraceWriter


def test_writer_appends_only_validated_events(tmp_path: Path) -> None:
    path = tmp_path / "trace.jsonl"
    writer = TraceWriter(path)
    first = Route(kind="route", step=1, regime="calm", rho_max=0.5, gate="narrow")
    writer.write(first)
    with pytest.raises(ValidationError):
        writer.write({"kind": "route", "step": 2})
    writer.write({"kind": "route", "step": 2, "regime": "calm", "rho_max": 0.5, "gate": "narrow"})
    events = [Route.model_validate_json(line) for line in path.read_text().splitlines()]
    assert events == [first, Route(kind="route", step=2, regime="calm", rho_max=0.5, gate="narrow")]
