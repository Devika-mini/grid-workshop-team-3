import argparse
import json
from collections import deque
from collections.abc import Iterable
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Event, Lock, Thread
from types import TracebackType
from typing import Final, Self

_HOST: Final = "127.0.0.1"


@dataclass(frozen=True, slots=True)
class StubResponse:
    body: bytes
    status: int = 200
    delay_s: float = 0.0

    @classmethod
    def completion(cls, content: str, *, tokens: int | None = None, delay_s: float = 0.0) -> Self:
        envelope = {"choices": [{"message": {"content": content}}]}
        if tokens is not None:
            return cls(json.dumps({**envelope, "usage": {"total_tokens": tokens}}).encode(), delay_s=delay_s)
        return cls(json.dumps(envelope).encode(), delay_s=delay_s)


def scripted_responses() -> tuple[StubResponse, ...]:
    answer = json.dumps({"choice": "first", "reason": "stub choice"})
    return (
        StubResponse.completion(answer, tokens=17),
        StubResponse.completion(f"```json\n{answer}\n```"),
        StubResponse.completion(json.dumps({"choice": "not-an-option", "reason": "stub choice"})),
        StubResponse.completion("not JSON"),
        StubResponse.completion(answer, delay_s=1.0),
        StubResponse(b'{"error":"scripted upstream error"}', status=500),
    )


@dataclass(frozen=True, slots=True)
class StubRequest:
    path: str
    authorization: str | None = field(repr=False)
    body: bytes


class StubLLMServer:
    """Loopback-only scripted server; pass a response iterable to override the default queue."""

    def __init__(self, responses: Iterable[StubResponse] | None = None, *, port: int = 0) -> None:
        self.requests: list[StubRequest] = []
        requests = self.requests
        pending = deque(scripted_responses() if responses is None else responses)
        lock = Lock()
        self._stop: Event = Event()
        stop = self._stop

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: object) -> None:
                return

            def do_POST(self) -> None:
                if not self.path.endswith("/chat/completions"):
                    self.send_error(404)
                    return
                body = self.rfile.read(int(self.headers.get("Content-Length", "0")))
                with lock:
                    requests.append(StubRequest(self.path, self.headers.get("Authorization"), body))
                    response = pending.popleft() if pending else StubResponse(b'{"error":"script exhausted"}', 500)
                if stop.wait(response.delay_s):
                    return
                try:
                    self.send_response(response.status)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(response.body)))
                    self.end_headers()
                    _ = self.wfile.write(response.body)
                except (BrokenPipeError, ConnectionResetError):
                    return

        self._server: ThreadingHTTPServer = ThreadingHTTPServer((_HOST, port), Handler)
        self._thread: Thread = Thread(target=self.serve_forever, daemon=True)

    @property
    def port(self) -> int:
        return self._server.server_port

    @property
    def base_url(self) -> str:
        return f"http://{_HOST}:{self.port}"

    def serve_forever(self) -> None:
        with self._server:
            self._server.serve_forever(poll_interval=0.01)

    def __enter__(self) -> Self:
        self._thread.start()
        return self

    def __exit__(
        self, exc_type: type[BaseException] | None, exc: BaseException | None, traceback: TracebackType | None,
    ) -> None:
        self._stop.set()
        self._server.shutdown()
        self._thread.join()


class _Arguments(argparse.Namespace):
    def __init__(self) -> None:
        super().__init__()
        self.port: int = 0


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the local scripted LLM stub")
    _ = parser.add_argument("--port", type=int)
    args = _Arguments()
    _ = parser.parse_args(namespace=args)
    stub = StubLLMServer(port=args.port)
    print(stub.port, flush=True)
    try:
        stub.serve_forever()
    except KeyboardInterrupt:
        return


if __name__ == "__main__":
    main()
