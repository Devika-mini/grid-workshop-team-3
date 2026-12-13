from collections.abc import Mapping
from pathlib import Path

from pydantic import BaseModel

from grid_ensemble.contract import TraceEvent
from grid_ensemble.observability.models import JSONValue, TraceRecord


class TraceWriter:
    """Append validated events to a JSONL file, closing it after every write."""

    def __init__(self, path: str | Path) -> None:
        self.path: Path = Path(path)

    def write(self, event: TraceEvent | Mapping[str, JSONValue]) -> None:
        payload = event.model_dump() if isinstance(event, BaseModel) else dict(event)
        validated = TraceRecord.model_validate(payload, strict=True).root
        with self.path.open("a", encoding="utf-8") as stream:
            _ = stream.write(validated.model_dump_json() + "\n")
