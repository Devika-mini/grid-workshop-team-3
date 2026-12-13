"""`make check`: the golden R0 run, its comparison, and the seam-artifact hand-off.

Runs `SingleAgentRunner` with the do-nothing agent on the first dev scenario for 20 steps,
compares the trace and result against `eval/golden/`, copies the real artifacts over
`observability/seam_artifact/`, then posts them to a collector on port 0 with an
instructor token. The posted trace has one duplicate and one out-of-order line; the
collector must still accept it.

Regenerate the golden files after a contract change with::

    uv run python -m grid_ensemble.eval.check --update-golden
"""

import json
import re
import shutil
import sys
import shutil
import sys
from contextlib import closing
from http.client import HTTPConnection
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from typing import Final

from grid_ensemble.agents.do_nothing import DoNothingAgent
from grid_ensemble.control.runner import SingleAgentRunner
from grid_ensemble.eval.run import run
from grid_ensemble.observability.auth import TokenPolicy
from grid_ensemble.observability.collector import make_server

GOLDEN_DIR: Final = Path(__file__).resolve().parent / "golden"
SEAM_DIR: Final = Path(__file__).resolve().parents[1] / "observability" / "seam_artifact"
MAX_STEPS: Final = 20
TEAM: Final = "golden"
TOKEN: Final = "check-instructor"


def _load(path: Path) -> dict[str, object]:
    loaded: object = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(loaded, dict):
        raise TypeError(f"{path} is not a JSON object")
    return loaded


def _mask(result: dict[str, object]) -> dict[str, object]:
    """`created_at` is the run's wall clock; the golden comparison ignores it."""
    masked = dict(result)
    _ = masked.pop("created_at", None)
    return masked


_PROPOSAL_ID = re.compile(r'"proposal_id":"[^"]*"')


def _normalise(line: str) -> str:
    """A proposal_id is random per run; compare its slot, not its value."""
    return _PROPOSAL_ID.sub('"proposal_id":"<id>"', line)


def _compare(actual_trace: Path, actual_result: Path) -> list[str]:
    problems: list[str] = []
    expected_trace = [_normalise(line) for line in
                      (GOLDEN_DIR / "trace.jsonl").read_text(encoding="utf-8").splitlines()]
    actual_lines = [_normalise(line) for line in
                    actual_trace.read_text(encoding="utf-8").splitlines()]
    if actual_lines != expected_trace:
        first = next(
            (i for i, (a, e) in enumerate(zip(actual_lines, expected_trace)) if a != e),
            min(len(actual_lines), len(expected_trace)),
        )
        problems.append(f"trace differs at line {first}: got {actual_lines[first:first + 1]}")
    if _mask(_load(actual_result)) != _mask(_load(GOLDEN_DIR / "result.json")):
        problems.append("result differs from eval/golden/result.json (created_at ignored)")
    return problems


def _body_for_collector(trace_path: Path) -> bytes:
    """The trace plus one out-of-order line and one duplicate the collector must absorb."""
    lines = [line for line in trace_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    moved = next(line for line in lines if json.loads(line)["kind"] == "commit")
    return ("\n".join([*lines, moved, lines[0]]) + "\n").encode()


def _request(
    port: int, method: str, path: str, body: bytes | None, content_type: str, token: str = TOKEN
) -> int:
    headers: dict[str, str] = {"Authorization": f"Bearer {token}"} if token else {}
    if body is not None:
        headers["Content-Type"] = content_type
    with closing(HTTPConnection("127.0.0.1", port, timeout=10)) as connection:
        connection.request(method, path, body, headers)
        with connection.getresponse() as response:
            _ = response.read()
            return response.status


def _seam(artifacts_trace: Path, artifacts_result: Path) -> list[str]:
    """Copy the real artifacts over the seam stand-ins and prove a collector accepts them."""
    SEAM_DIR.mkdir(parents=True, exist_ok=True)
    _ = shutil.copyfile(artifacts_trace, SEAM_DIR / "trace.jsonl")
    _ = shutil.copyfile(artifacts_result, SEAM_DIR / "result.json")
    problems: list[str] = []
    policy = TokenPolicy(teams={}, instructor=TOKEN)
    with TemporaryDirectory() as state_dir, make_server(
        "127.0.0.1", 0, Path(state_dir), policy
    ) as server:
        worker = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01})
        worker.start()
        try:
            port = server.server_port
            status = _request(port, "POST", "/results", (SEAM_DIR / "result.json").read_bytes(), "application/json")
            if not 200 <= status < 300:
                problems.append(f"POST /results answered {status}")
            status = _request(port, "POST", f"/traces?team={TEAM}", _body_for_collector(SEAM_DIR / "trace.jsonl"), "application/x-ndjson")
            if not 200 <= status < 300:
                problems.append(f"POST /traces answered {status}")
            if _request(port, "GET", "/state.json", None, "application/json") != 200:
                problems.append("GET /state.json did not answer 200")
            if _request(port, "GET", f"/teams/{TEAM}/trace", None, "text/html") != 200:
                problems.append("GET /teams/<team>/trace did not answer 200")
        finally:
            server.shutdown()
            worker.join()
    return problems


def _write_golden() -> None:
    """Regenerate `eval/golden/trace.jsonl` and `result.json` from the R0 run."""
    with TemporaryDirectory() as work:
        artifacts = run(
            SingleAgentRunner(), [DoNothingAgent()], "dev", TEAM,
            GOLDEN_DIR / "prediction.json", Path(work), max_steps=MAX_STEPS, only_first=True,
        )
        _ = shutil.copyfile(artifacts.trace_path, GOLDEN_DIR / "trace.jsonl")
        _ = shutil.copyfile(artifacts.result_path, GOLDEN_DIR / "result.json")
    print("check: golden trace and result regenerated from the R0 run")


def main(argv: list[str] | None = None) -> int:
    """Run the golden check; return 0 on success."""
    arguments = argv if argv is not None else sys.argv[1:]
    if arguments == ["--update-golden"]:
        _write_golden()
        return 0
    if arguments:
        print("usage: python -m grid_ensemble.eval.check [--update-golden]", file=sys.stderr)
        return 2
    with TemporaryDirectory() as work:
        artifacts = run(
            SingleAgentRunner(), [DoNothingAgent()], "dev", TEAM,
            GOLDEN_DIR / "prediction.json", Path(work),
            max_steps=MAX_STEPS, only_first=True,
        )
        problems = _compare(artifacts.trace_path, artifacts.result_path)
        if not problems:
            problems = _seam(artifacts.trace_path, artifacts.result_path)
    if problems:
        for problem in problems:
            print(f"check: {problem}", file=sys.stderr)
        return 1
    print("check: golden run matches; seam artifacts copied and accepted by a collector")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
