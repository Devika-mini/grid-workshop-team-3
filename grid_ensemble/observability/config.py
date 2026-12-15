"""Where the collector address comes from, so students set it once.

Resolution order (first hit wins): explicit argument, environment variable,
`.env` in the starter root (written by `make setup`, gitignored), or
`collector.json` in the starter root (a committed template, no secrets).
Returns None when nothing is configured, which means "just don't post".
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Final

_STARTER_ROOT: Final = Path(__file__).resolve().parents[2]
_ENV_FILE: Final = _STARTER_ROOT / ".env"
_JSON_FILE: Final = _STARTER_ROOT / "collector.json"

Pair = tuple[str, str, str]  # url, token, team


def _read_env_file(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.is_file():
        return values
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        values[key.strip()] = value.strip()
    return values


def _read_json_file(path: Path) -> dict[str, str]:
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}
    if not isinstance(data, dict):
        return {}
    return {str(k): str(v) for k, v in data.items() if v is not None}


def load_config() -> Pair | None:
    """Return (url, token, team), or None when no collector is configured."""
    file_values = {**_read_json_file(_JSON_FILE), **_read_env_file(_ENV_FILE)}
    url = os.environ.get("COLLECTOR_URL") or file_values.get("COLLECTOR_URL", "")
    token = os.environ.get("COLLECTOR_TOKEN") or file_values.get("COLLECTOR_TOKEN", "")
    team = os.environ.get("COLLECTOR_TEAM") or file_values.get("COLLECTOR_TEAM", "")
    if not url:
        return None
    return url, token, team
def load_team() -> str:
    """The configured team name: environment first, then `collector.json` and `.env`.

    Unlike `load_config`, this works when only `COLLECTOR_TEAM` is set (no URL),
    which is the whole student-side `.env` written by `make setup TEAM=team-N`.
    """
    file_values = {**_read_json_file(_JSON_FILE), **_read_env_file(_ENV_FILE)}
    return os.environ.get("COLLECTOR_TEAM") or file_values.get("COLLECTOR_TEAM", "")
