"""Write the JSON Schema of every trace event into `contract/schema/`.

    uv run python -m grid_ensemble.contract.export_schema
"""

import json
from pathlib import Path

from pydantic import TypeAdapter

from grid_ensemble.contract.events import EVENT_MODELS, TraceEvent

SCHEMA_DIR = Path(__file__).parent / "schema"
UNION_NAME = "trace_event"


def export_schemas(out_dir: Path = SCHEMA_DIR) -> list[Path]:
    """Write `<kind>.schema.json` per event model plus `trace_event.schema.json`; return the paths."""
    out_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for kind, model in EVENT_MODELS:
        schema = model.model_json_schema()
        schema["title"] = kind
        written.append(_write(out_dir / f"{kind}.schema.json", schema))
    union = TypeAdapter(TraceEvent).json_schema()
    union["title"] = UNION_NAME
    written.append(_write(out_dir / f"{UNION_NAME}.schema.json", union))
    return written


def _write(path: Path, schema: dict[str, object]) -> Path:
    path.write_text(json.dumps(schema, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return path


if __name__ == "__main__":
    for written in export_schemas():
        print(written)
