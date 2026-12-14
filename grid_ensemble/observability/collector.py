"""Run with COLLECTOR_PORT or --port; results append to COLLECTOR_STATE_DIR/results.jsonl."""

import argparse
import json
import os
import ssl
from hashlib import sha256
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock
from typing import Final, final
from urllib.parse import parse_qs, unquote

from pydantic import ValidationError

from grid_ensemble.contract import TraceEvent
from grid_ensemble.observability.auth import TokenPolicy
from grid_ensemble.observability.models import (
    Announcement,
    Hint,
    InvalidTrace,
    ResultRow,
    Snapshot,
    parse_trace,
)
from grid_ensemble.observability.pages import leaderboard_page, trace_page

MAX_BODY: Final = 5 * 1024 * 1024


def _row_digest(row: ResultRow) -> str:
    """A stable digest of the row's canonical JSON, used to ignore a retried post."""
    canonical = json.dumps(row.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))
    return sha256(canonical.encode()).hexdigest()


@final
class CollectorServer(ThreadingHTTPServer):
    def __init__(self, address: tuple[str, int], state_dir: Path, policy: TokenPolicy) -> None:
        self.state_dir = state_dir
        self.policy = policy
        self.lock = Lock()
        self.results: list[ResultRow] = []
        self.result_digests: set[str] = set()
        self.hints: dict[tuple[str, str], Hint] = {}
        self.announcements: list[Announcement] = []
        self.traces: dict[str, tuple[TraceEvent, ...]] = {}
        super().__init__(address, CollectorHandler)

    def snapshot(self) -> Snapshot:
        with self.lock:
            return Snapshot(
                results=tuple(self.results), hints=tuple(self.hints.values()),
                announcements=tuple(self.announcements),
            )

    def append_result(self, row: ResultRow) -> None:
        digest = _row_digest(row)
        with self.lock:
            if digest in self.result_digests:
                return
            self.state_dir.mkdir(parents=True, exist_ok=True)
            with (self.state_dir / "results.jsonl").open("a", encoding="utf-8") as log:
                _ = log.write(row.model_dump_json() + "\n")
                log.flush()
            self.results.append(row)
            self.result_digests.add(digest)


@final
class CollectorHandler(BaseHTTPRequestHandler):
    timeout = 5

    @property
    def collector(self) -> CollectorServer:
        assert isinstance(self.server, CollectorServer)
        return self.server

    def _respond(self, status: HTTPStatus, body: str, media_type: str = "application/json") -> None:
        data = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", f"{media_type}; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        _ = self.wfile.write(data)

    def _authorize(self, team: str | None, *, instructor_only: bool = False) -> bool:
        status = self.collector.policy.status(
            self.headers.get("Authorization"), team, instructor_only=instructor_only
        )
        if status is None:
            return True
        reason = "unauthorized" if status is HTTPStatus.UNAUTHORIZED else "forbidden"
        self._respond(status, json.dumps({"error": reason}))
        return False

    def _read_body(self) -> bytes | None:
        lengths = self.headers.get_all("Content-Length") or []
        if self.headers.get("Transfer-Encoding") is not None:
            self._respond(HTTPStatus.BAD_REQUEST, '{"error":"Transfer-Encoding is not supported"}')
            return None
        if not lengths:
            self._respond(HTTPStatus.LENGTH_REQUIRED, '{"error":"Content-Length is required"}')
            return None
        length_header = lengths[0]
        if len(lengths) != 1 or not length_header.isascii() or not length_header.isdecimal():
            self._respond(HTTPStatus.BAD_REQUEST, '{"error":"Invalid Content-Length"}')
            return None
        digits = length_header.lstrip("0") or "0"
        length = int(digits) if len(digits) <= 9 else MAX_BODY + 1
        if length > MAX_BODY:
            self._respond(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, '{"error":"Body exceeds 5 MiB"}')
            # Let clients that finish sending before reading receive the refusal.
            remaining = min(length, 2 * MAX_BODY)
            while remaining:
                chunk = self.rfile.read1(min(remaining, 64 * 1024))
                if not chunk:
                    break
                remaining -= len(chunk)
            return None
        body = self.rfile.read(length)
        if len(body) != length:
            self._respond(HTTPStatus.BAD_REQUEST, '{"error":"Incomplete request body"}')
            return None
        return body

    def do_POST(self) -> None:
        body = self._read_body()
        if body is None:
            return
        path, _, query = self.path.partition("?")
        state = self.collector
        try:
            match path:
                case "/results":
                    row = ResultRow.model_validate_json(body)
                    if not self._authorize(row.team):
                        return
                    state.append_result(row)
                case "/traces":
                    teams = parse_qs(query, keep_blank_values=True).get("team", [])
                    if len(teams) != 1 or not teams[0]:
                        self._respond(HTTPStatus.BAD_REQUEST, '{"error":"One team is required"}')
                        return
                    if not self._authorize(teams[0]):
                        return
                    events = parse_trace(body)
                    with state.lock:
                        state.traces[teams[0]] = events
                case "/hints":
                    if not self._authorize(None, instructor_only=True):
                        return
                    hint = Hint.model_validate_json(body)
                    with state.lock:
                        state.hints[hint.team, hint.rung] = hint
                case "/announcements":
                    if not self._authorize(None, instructor_only=True):
                        return
                    announcement = Announcement.model_validate_json(body)
                    with state.lock:
                        state.announcements.append(announcement)
                case _:
                    self._respond(HTTPStatus.NOT_FOUND, '{"error":"Unknown endpoint"}')
                    return
        except ValidationError as error:
            self._respond(HTTPStatus.BAD_REQUEST, error.json(include_input=False, include_context=False))
        except InvalidTrace as error:
            self._respond(HTTPStatus.BAD_REQUEST, json.dumps({"violations": error.violations}))
        except OSError as error:
            self.log_error("Failed to store result: %s", error)
            self._respond(HTTPStatus.INTERNAL_SERVER_ERROR, '{"error":"Could not store result"}')
        else:
            self._respond(HTTPStatus.CREATED, '{"ok":true}')

    def do_GET(self) -> None:
        path, _, query = self.path.partition("?")
        state = self.collector
        if path == "/":
            self._respond(HTTPStatus.OK, leaderboard_page(state.snapshot()), "text/html")
            return
        if path == "/state.json":
            names = parse_qs(query, keep_blank_values=True).get("team")
            if names is not None and (len(names) != 1 or not names[0]):
                self._respond(HTTPStatus.BAD_REQUEST, '{"error":"One team is required"}')
                return
            requested = names[0] if names else None
            if not self._authorize(requested):
                return
            caller = state.policy.team(self.headers.get("Authorization"))
            snapshot = state.snapshot().for_team(caller)
            self._respond(HTTPStatus.OK, snapshot.model_dump_json())
            return
        segments = path.split("/")
        if len(segments) == 4 and segments[1] == "teams" and segments[3] == "trace":
            team = unquote(segments[2])
            if not self._authorize(team):
                return
            with state.lock:
                events = state.traces.get(team)
            if events is not None:
                self._respond(HTTPStatus.OK, trace_page(team, events), "text/html")
                return
        self._respond(HTTPStatus.NOT_FOUND, '{"error":"Unknown endpoint or team trace"}')



def _tls_context() -> ssl.SSLContext | None:
    """TLS when the operator supplies a certificate and key."""
    cert = os.environ.get("COLLECTOR_TLS_CERT")
    key = os.environ.get("COLLECTOR_TLS_KEY")
    if not cert or not key:
        return None
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(cert, key)
    return context


def make_server(
    host: str, port: int, state_dir: Path | None = None, policy: TokenPolicy | None = None
) -> CollectorServer:
    directory = state_dir if state_dir is not None else Path(
        os.environ.get("COLLECTOR_STATE_DIR", "observability/state")
    )
    active = policy if policy is not None else TokenPolicy.from_env(
        os.environ.get("COLLECTOR_TEAM_TOKENS", ""),
        os.environ.get("COLLECTOR_INSTRUCTOR_TOKEN", ""),
    )
    server = CollectorServer((host, port), directory, active)
    tls = _tls_context()
    if tls is not None:
        server.socket = tls.wrap_socket(server.socket, server_side=True)
    return server


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    _ = parser.add_argument("--host", default=os.environ.get("COLLECTOR_HOST"))
    _ = parser.add_argument("--port", type=int, default=os.environ.get("COLLECTOR_PORT"))
    # A pre-populated Namespace would stop argparse from applying the env-based
    # defaults (the attributes already exist), so parse into a plain Namespace.
    args = parser.parse_args()
    port = args.port
    if args.host is None or port is None:
        parser.error("set --host and --port, or COLLECTOR_HOST and COLLECTOR_PORT")
    if not 0 <= port <= 65535:
        parser.error("the port must be in 0..65535")
    with make_server(args.host, port) as server:
        print(server.server_port, flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            return


if __name__ == "__main__":
    main()
