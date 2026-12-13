"""`make preflight` posts exactly one result row and one trace when COLLECTOR_URL is set."""

from collections.abc import Iterator
from contextlib import closing
from http.client import HTTPConnection
from pathlib import Path
from threading import Thread

import pytest

from grid_ensemble.observability.collector import make_server
from grid_ensemble.observability.models import Snapshot
from grid_ensemble.preflight import main


@pytest.fixture
def collector(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[int]:
    monkeypatch.setenv("COLLECTOR_INSTRUCTOR_TOKEN", "preflight-instructor")
    monkeypatch.setenv("COLLECTOR_TOKEN", "preflight-instructor")
    server = make_server("127.0.0.1", 0, tmp_path / "state")
    worker = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01})
    worker.start()
    port = server.server_port
    monkeypatch.setenv("COLLECTOR_URL", f"http://127.0.0.1:{port}")
    try:
        yield port
    finally:
        server.shutdown()
        worker.join()


def _state(port: int) -> Snapshot:
    with closing(HTTPConnection("127.0.0.1", port, timeout=10)) as connection:
        connection.request("GET", "/state.json", headers={"Authorization": "Bearer preflight-instructor"})
        with connection.getresponse() as response:
            return Snapshot.model_validate_json(response.read())


def test_preflight_posts_one_row_and_one_trace(collector: int) -> None:
    # Given a running collector and COLLECTOR_URL, when preflight runs,
    assert main() == 0
    # then the collector holds exactly one result row and one trace for the preflight team.
    state = _state(collector)
    (row,) = state.results
    assert row.team == "preflight"
    assert len(row.prediction_digest) == 64
    with closing(HTTPConnection("127.0.0.1", collector, timeout=10)) as connection:
        connection.request("GET", "/teams/preflight/trace", headers={"Authorization": "Bearer preflight-instructor"})
        with connection.getresponse() as response:
            assert response.status == 200


def test_preflight_posts_nothing_without_collector(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    # Given no COLLECTOR_URL, when preflight runs, then it says it posted nothing.
    monkeypatch.delenv("COLLECTOR_URL", raising=False)
    assert main() == 0
    lines = capsys.readouterr().out.strip().splitlines()
    assert len(lines) == 2
    assert lines[-1].startswith("COLLECTOR_URL is not set")
