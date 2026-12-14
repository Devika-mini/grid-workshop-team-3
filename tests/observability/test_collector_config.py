"""Collector configuration: explicit args > environment > .env > collector.json."""

import json
from pathlib import Path

import pytest

from grid_ensemble.observability import config


@pytest.fixture()
def scratch(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("COLLECTOR_URL", "")
    monkeypatch.delenv("COLLECTOR_TOKEN", raising=False)
    monkeypatch.delenv("COLLECTOR_TEAM", raising=False)
    monkeypatch.setattr(config, "_ENV_FILE", tmp_path / ".env")
    monkeypatch.setattr(config, "_JSON_FILE", tmp_path / "collector.json")
    return tmp_path


def test_none_when_nothing_configured(scratch: Path) -> None:
    assert config.load_config() is None


def test_json_file_used_when_env_silent(scratch: Path) -> None:
    (scratch / "collector.json").write_text(
        json.dumps({"COLLECTOR_URL": "http://127.0.0.1:9", "COLLECTOR_TOKEN": "t", "COLLECTOR_TEAM": "team-0"})
    )
    assert config.load_config() == ("http://127.0.0.1:9", "t", "team-0")


def test_env_file_beats_json(scratch: Path) -> None:
    (scratch / "collector.json").write_text(json.dumps({"COLLECTOR_URL": "http://json.example"}))
    (scratch / ".env").write_text("COLLECTOR_URL=http://dotenv.example\nCOLLECTOR_TOKEN=dt\n")
    assert config.load_config() == ("http://dotenv.example", "dt", "")


def test_environment_beats_files(scratch: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (scratch / ".env").write_text("COLLECTOR_URL=http://dotenv.example\n")
    monkeypatch.setenv("COLLECTOR_URL", "http://shell.example")
    monkeypatch.setenv("COLLECTOR_TEAM", "team-1")
    assert config.load_config() == ("http://shell.example", "", "team-1")
