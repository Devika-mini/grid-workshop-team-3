"""Collector bearer-token roles: 401/403, each role's calls, and a public leaderboard."""

import json
from collections.abc import Iterator
from http.client import HTTPConnection
from pathlib import Path
from threading import Thread

import pytest

from grid_ensemble.contract import Route
from grid_ensemble.observability.auth import TokenPolicy
from grid_ensemble.observability.collector import make_server
from grid_ensemble.observability.models import Snapshot

ALPHA = "alpha-token"
BETA = "beta-token"
INSTRUCTOR = "instructor-token"
POLICY = TokenPolicy(teams={"alpha": ALPHA, "beta": BETA}, instructor=INSTRUCTOR)


@pytest.fixture
def collector(tmp_path: Path) -> Iterator[int]:
    with make_server("127.0.0.1", 0, tmp_path, POLICY) as server:
        thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01})
        thread.start()
        try:
            yield server.server_port
        finally:
            server.shutdown()
            thread.join()


def _request(
    port: int, method: str, path: str, body: bytes | None = None, token: str | None = None
) -> tuple[int, str]:
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    if body is not None:
        headers["Content-Type"] = "application/json"
    connection = HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        connection.request(method, path, body, headers)
        with connection.getresponse() as response:
            return response.status, response.read().decode()
    finally:
        connection.close()


def _row(team: str) -> bytes:
    return json.dumps({
        "team": team, "rung": "r1", "strategy": "ensemble", "agent_ids": ["a"],
        "battery_id": "b", "manifest_digest": "a" * 64, "prediction_digest": "b" * 64,
        "worst": 0.5, "mean": 0.6, "per_scenario": {"s1": 0.5},
        "created_at": "2026-01-01T00:00:00Z",
    }).encode()


def _trace() -> bytes:
    return (Route(kind="route", step=1, regime="calm", rho_max=0.5, gate="single").model_dump_json() + "\n").encode()


@pytest.mark.parametrize("method,path,body", [
    ("POST", "/results", _row("alpha")),
    ("POST", "/traces?team=alpha", _trace()),
    ("POST", "/hints", b'{"team":"alpha","rung":"r1"}'),
    ("POST", "/announcements", b'{"text":"hello"}'),
    ("GET", "/state.json", None),
    ("GET", "/teams/alpha/trace", None),
])
def test_missing_token_is_401(collector: int, method: str, path: str, body: bytes | None) -> None:
    assert _request(collector, method, path, body)[0] == 401


def test_unrecognised_token_is_401(collector: int) -> None:
    assert _request(collector, "GET", "/state.json", token="nope")[0] == 401


def test_team_token_for_another_team_is_403(collector: int) -> None:
    assert _request(collector, "POST", "/results", _row("beta"), ALPHA)[0] == 403
    assert _request(collector, "POST", "/traces?team=beta", _trace(), ALPHA)[0] == 403
    assert _request(collector, "GET", "/teams/beta/trace", token=ALPHA)[0] == 403
    assert _request(collector, "POST", "/hints", b'{"team":"alpha","rung":"r1"}', ALPHA)[0] == 403


def test_team_token_can_post_and_read_its_own_work(collector: int) -> None:
    assert _request(collector, "POST", "/results", _row("alpha"), ALPHA)[0] == 201
    assert _request(collector, "POST", "/traces?team=alpha", _trace(), ALPHA)[0] == 201
    assert _request(collector, "GET", "/teams/alpha/trace", token=ALPHA)[0] == 200
    assert _request(collector, "GET", "/state.json", token=ALPHA)[0] == 200


def test_instructor_can_post_hints_and_announcements(collector: int) -> None:
    assert _request(collector, "POST", "/hints", b'{"team":"alpha","rung":"r1"}', INSTRUCTOR)[0] == 201
    assert _request(collector, "POST", "/announcements", b'{"text":"hello"}', INSTRUCTOR)[0] == 201
    assert _request(collector, "POST", "/results", _row("beta"), INSTRUCTOR)[0] == 201
    assert _request(collector, "POST", "/traces?team=beta", _trace(), INSTRUCTOR)[0] == 201


def test_leaderboard_stays_public(collector: int) -> None:
    status, _ = _request(collector, "GET", "/")
    assert status == 200


def test_identical_result_is_stored_once(collector: int, tmp_path: Path) -> None:
    body = _row("alpha")
    assert _request(collector, "POST", "/results", body, ALPHA)[0] == 201
    assert _request(collector, "POST", "/results", body, ALPHA)[0] == 201
    state = Snapshot.model_validate_json(_request(collector, "GET", "/state.json", token=ALPHA)[1])
    assert len(state.results) == 1
    assert len((tmp_path / "results.jsonl").read_text().splitlines()) == 1


def test_state_json_is_scoped_for_a_team_and_full_for_the_instructor(collector: int) -> None:
    assert _request(collector, "POST", "/results", _row("alpha"), ALPHA)[0] == 201
    assert _request(collector, "POST", "/results", _row("beta"), INSTRUCTOR)[0] == 201
    assert _request(collector, "POST", "/hints", b'{"team":"alpha","rung":"r1"}', INSTRUCTOR)[0] == 201
    assert _request(collector, "POST", "/hints", b'{"team":"beta","rung":"r1"}', INSTRUCTOR)[0] == 201
    assert _request(collector, "POST", "/announcements", b'{"text":"round two"}', INSTRUCTOR)[0] == 201
    own = Snapshot.model_validate_json(_request(collector, "GET", "/state.json", token=ALPHA)[1])
    assert [row.team for row in own.results] == ["alpha"]
    assert [hint.team for hint in own.hints] == ["alpha"]
    assert [announcement.text for announcement in own.announcements] == ["round two"]
    full = Snapshot.model_validate_json(_request(collector, "GET", "/state.json", token=INSTRUCTOR)[1])
    assert {row.team for row in full.results} == {"alpha", "beta"}
    assert {hint.team for hint in full.hints} == {"alpha", "beta"}
    assert _request(collector, "GET", "/state.json?team=alpha", token=ALPHA)[0] == 200
    assert _request(collector, "GET", "/state.json?team=beta", token=ALPHA)[0] == 403
