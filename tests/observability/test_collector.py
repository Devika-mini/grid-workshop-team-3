import json
from collections.abc import Iterator
from http import HTTPStatus
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

import pytest

from grid_ensemble.observability import client
from grid_ensemble.observability.client import CollectorError, post_announcement, post_hint, post_result
from grid_ensemble.observability.auth import TokenPolicy
from grid_ensemble.observability.collector import make_server
from grid_ensemble.observability.models import ResultRow, Snapshot
from grid_ensemble.observability.models import Snapshot


INSTRUCTOR = "test-instructor"
TEAM_TOKENS = (
    "Alpha=alpha-token,Beta=beta-token,Client=client-token,"
    "Rejected=rejected-token,broken=broken-token,grid one=grid-token"
)


@pytest.fixture
def collector(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[int]:
    monkeypatch.setenv("COLLECTOR_STATE_DIR", str(tmp_path))
    monkeypatch.setenv("COLLECTOR_INSTRUCTOR_TOKEN", INSTRUCTOR)
    monkeypatch.setenv("COLLECTOR_TEAM_TOKENS", TEAM_TOKENS)
    with make_server("127.0.0.1", 0) as server:
        thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01})
        thread.start()
        try:
            yield server.server_port
        finally:
            server.shutdown()
            thread.join()


def request(port: int, path: str, body: bytes | None = None, token: str = INSTRUCTOR) -> tuple[int, str]:
    connection = HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        connection.request("GET" if body is None else "POST", path, body, headers)
        with connection.getresponse() as response:
            return response.status, response.read().decode()
    finally:
        connection.close()


def row(team: str, worst: float, mean: float) -> dict[str, str | list[str] | float | dict[str, float]]:
    return {
        "team": team, "rung": "r1", "strategy": "ensemble", "agent_ids": ["a"],
        "battery_id": "b", "manifest_digest": "a" * 64, "prediction_digest": "b" * 64,
        "worst": worst, "mean": mean, "per_scenario": {"s1": worst},
        "created_at": "2026-01-01T00:00:00Z",
    }


def test_leaderboard_ranks_by_worst_then_mean(collector: int, tmp_path: Path) -> None:
    for team, worst, mean in [("Alpha", 0.8, 0.85), ("Beta", 0.4, 0.99), ("Gamma", 0.8, 0.9)]:
        assert request(collector, "/results", json.dumps(row(team, worst, mean)).encode())[0] == 201
    status, html = request(collector, "/")
    assert status == 200
    assert html.index("Gamma") < html.index("Alpha") < html.index("Beta")
    assert '<meta http-equiv="refresh" content="5">' in html
    assert len((tmp_path / "results.jsonl").read_text().splitlines()) == 3


@pytest.mark.parametrize("digest", [None, "invalid"])
def test_bad_prediction_digest_is_not_stored(collector: int, tmp_path: Path, digest: str | None) -> None:
    result = row("Rejected", 0.8, 0.9)
    if digest is None:
        del result["prediction_digest"]
    else:
        result["prediction_digest"] = digest
    assert request(collector, "/results", json.dumps(result).encode())[0] == 400
    assert Snapshot.model_validate_json(request(collector, "/state.json")[1]).results == ()
    log = tmp_path / "results.jsonl"
    assert not log.exists() or not log.read_text()


def test_trace_is_sorted_and_deduplicated(collector: int) -> None:
    from grid_ensemble.contract import Route

    first = Route(step=1, kind="route", regime="calm", rho_max=0.5, gate="early")
    second = Route(step=2, kind="route", regime="calm", rho_max=0.6, gate="late")
    lines = "\n".join(e.model_dump_json() for e in (second, first, second)).encode()
    assert request(collector, "/traces?team=grid%20one", lines)[0] == 201
    status, html = request(collector, "/teams/grid%20one/trace")
    assert status == 200
    assert html.count("<td>route</td>") == 2
    assert html.index("<td>1</td>") < html.index("<td>2</td>")


def test_invalid_trace_reports_violations(collector: int) -> None:
    line = b'{"step":1,"kind":"commit","agent_id":null,"arbitrator":"rule","proposal_id":"p1","action_digest":"abc"}'
    status, body = request(collector, "/traces?team=broken", line)
    assert status == 400
    assert "expected route" in json.loads(body)["violations"][0]
    assert request(collector, "/teams/broken/trace")[0] == 404


def test_hint_and_latest_announcement_are_visible(collector: int) -> None:
    assert request(collector, "/results", json.dumps(row("Alpha", 0.5, 0.6)).encode())[0] == 201
    assert request(collector, "/hints", b'{"team":"Alpha","rung":"r1"}')[0] == 201
    assert request(collector, "/announcements", b'{"text":"Earlier"}')[0] == 201
    assert request(collector, "/announcements", b'{"text":"Next <round>"}')[0] == 201
    _, html = request(collector, "/")
    assert "hinted, not mastered" in html
    assert html.index("Next &lt;round&gt;") < html.index("<table>")
    assert "Earlier" not in html
    state = Snapshot.model_validate_json(request(collector, "/state.json")[1])
    assert [(hint.team, hint.rung) for hint in state.hints] == [("Alpha", "r1")]
    assert state.announcements[-1].text == "Next <round>"


def test_six_megabyte_body_is_refused(collector: int) -> None:
    assert request(collector, "/results", b" " * (6 * 1024 * 1024))[0] == 413


def test_client_reads_url_and_posts_to_collector(collector: int, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("COLLECTOR_URL", f"http://127.0.0.1:{collector}/")
    monkeypatch.setenv("COLLECTOR_TOKEN", INSTRUCTOR)
    post_result(row("Client", 0.5, 0.6))
    post_hint("Client", "r1")
    post_announcement("Posted by client")
    state = Snapshot.model_validate_json(request(collector, "/state.json")[1])
    assert state.results[0].team == state.hints[0].team == "Client"
    assert state.announcements[0].text == "Posted by client"


class _FailingHandler(BaseHTTPRequestHandler):
    def do_POST(self) -> None:
        self.send_error(HTTPStatus.INTERNAL_SERVER_ERROR)


def test_client_retries_three_times_then_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    delays: list[float] = []

    def record(delay: float) -> None:
        delays.append(delay)

    monkeypatch.setattr(client, "_BACKOFF", (0.1, 0.2, 0.4))
    monkeypatch.setattr(client, "sleep", record)
    with ThreadingHTTPServer(("127.0.0.1", 0), _FailingHandler) as server:
        thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01})
        thread.start()
        try:
            with pytest.raises(CollectorError, match=r"POST /results failed \(HTTP 500; attempt 4\)"):
                post_result(row("Client", 0.5, 0.6), f"http://127.0.0.1:{server.server_port}")
        finally:
            server.shutdown()
            thread.join()
    assert delays == [0.1, 0.2, 0.4]


def test_dedupe_key_is_recorded_only_after_a_failed_append_is_retried(tmp_path: Path) -> None:
    blocked = tmp_path / "blocked"
    blocked.write_text("not a directory", encoding="utf-8")
    stored = ResultRow.model_validate_json(json.dumps(row("Alpha", 0.5, 0.6)))
    with make_server("127.0.0.1", 0, blocked, TokenPolicy(teams={}, instructor=INSTRUCTOR)) as server:
        with pytest.raises(OSError):
            server.append_result(stored)
        blocked.unlink()
        server.append_result(stored)
        assert server.snapshot().results == (stored,)
        assert len((blocked / "results.jsonl").read_text().splitlines()) == 1
