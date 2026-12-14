import json
import os
from collections.abc import Iterable, Mapping
from contextlib import closing
from http.client import HTTPConnection, HTTPException, HTTPSConnection
from time import sleep
from typing import Final
from urllib.parse import urlencode, urlsplit

from grid_ensemble.contract import TraceEvent
from grid_ensemble.observability.config import load_config
from grid_ensemble.observability.models import Announcement, Hint, JSONValue, ResultRow

_BACKOFF: Final = (0.1, 0.2, 0.4)


class CollectorError(RuntimeError):
    """The collector URL is missing or a submission did not succeed."""


def _post(path: str, body: bytes, url: str | None, content_type: str) -> None:
    config = load_config()
    if config is not None:
        cfg_url, cfg_token = config[0], config[1]
    else:
        cfg_url, cfg_token = "", ""
    base = url if url is not None else cfg_url
    try:
        parts = urlsplit(base)
        host = parts.hostname
        port = parts.port
        if parts.scheme not in {"http", "https"} or not host or parts.query or parts.fragment:
            raise ValueError("expected an HTTP(S) base URL")
    except ValueError as error:
        raise CollectorError("No collector configured: run `make setup` (see README) or set COLLECTOR_URL") from error

    headers = {"Content-Type": content_type}
    token = os.environ.get("COLLECTOR_TOKEN") or cfg_token
    if token:
        headers["Authorization"] = f"Bearer {token}"
        off_loopback = parts.scheme == "http" and host not in {"127.0.0.1", "localhost", "::1"}
        if off_loopback and os.environ.get("COLLECTOR_ALLOW_INSECURE") != "1":
            raise CollectorError(
                f"refusing to send a token over plain HTTP to {host}: anyone on the network can read it. "
                "Use https, or set COLLECTOR_ALLOW_INSECURE=1 only on a trusted network."
            )
    connection_type = HTTPSConnection if parts.scheme == "https" else HTTPConnection
    target = parts.path.rstrip("/") + path
    attempts = len(_BACKOFF) + 1
    for attempt in range(1, attempts + 1):
        try:
            with closing(connection_type(host, port, timeout=5)) as connection:
                connection.request("POST", target, body, headers)
                with connection.getresponse() as response:
                    status = response.status
        except (OSError, HTTPException) as error:
            if attempt == attempts:
                raise CollectorError(f"POST {path} failed after {attempt} attempts: {error}") from error
        else:
            if 200 <= status < 300:
                return
            if attempt == attempts or (status < 500 and status not in {408, 429}):
                raise CollectorError(f"POST {path} failed (HTTP {status}; attempt {attempt})")
        sleep(_BACKOFF[attempt - 1])


def post_result(result: ResultRow | Mapping[str, JSONValue], url: str | None = None) -> None:
    body = result.model_dump_json() if isinstance(result, ResultRow) else json.dumps(dict(result))
    _post("/results", body.encode(), url, "application/json")


def post_trace(team: str, events: Iterable[TraceEvent], url: str | None = None) -> None:
    """Post one trace as JSONL; the same serialized body is used on retries."""
    body = "".join(event.model_dump_json() + "\n" for event in events).encode()
    _post("/traces?" + urlencode({"team": team}), body, url, "application/x-ndjson")


def post_hint(team: str, rung: str, url: str | None = None) -> None:
    _post("/hints", Hint(team=team, rung=rung).model_dump_json().encode(), url, "application/json")


def post_announcement(text: str, url: str | None = None) -> None:
    _post("/announcements", Announcement(text=text).model_dump_json().encode(), url, "application/json")
