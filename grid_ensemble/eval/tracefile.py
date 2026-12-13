"""`trace.jsonl`: one trace event per line, with the event's own `scenario` field."""

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Final, TypeAlias

from grid_ensemble.contract import TraceEvent
from grid_ensemble.observability.models import TraceRecord

SCENARIO_FIELD: Final = "scenario"
TRACE_NAME: Final = "trace.jsonl"
RESULT_NAME: Final = "result.json"
SCORES_NAME: Final = "scores.json"
Line: TypeAlias = dict[str, object]


def trace_line(event: TraceEvent) -> str:
    """The event as one JSON line; the event carries its own scenario."""
    return event.model_dump_json() + "\n"


def read_trace(path: str | Path) -> list[Line]:
    """Every line of a trace file as a dictionary, in file order."""
    with Path(path).open(encoding="utf-8") as stream:
        lines = stream.read().splitlines()
    parsed: list[Line] = []
    for line in lines:
        if line.strip():
            record: object = json.loads(line)
            if not isinstance(record, dict):
                raise ValueError(f"{path}: a trace line is not a JSON object: {line[:60]}")
            parsed.append(record)
    return parsed


def scenarios_in(records: list[Line]) -> list[str]:
    """The scenario ids in the order they first appear in a trace."""
    return list(dict.fromkeys(str(record[SCENARIO_FIELD]) for record in records))


def scenario_events(records: list[Line], scenario: str) -> Iterator[TraceEvent]:
    """The events of one scenario, parsed back into the frozen event models."""
    for record in records:
        if record[SCENARIO_FIELD] == scenario:
            yield TraceRecord.model_validate(record).root
