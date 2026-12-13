import os
from collections.abc import Iterator, Sequence
from contextlib import closing
from datetime import datetime, timezone
from hashlib import sha256
from http.client import HTTPConnection
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread

from grid_ensemble.observability.auth import TokenPolicy
from grid_ensemble.contract import Commit, Fallback, Propose, Route, TraceEvent, Verify
from grid_ensemble.observability.client import post_result, post_trace
from grid_ensemble.observability.collector import make_server
from grid_ensemble.observability.emitter import TraceWriter
from grid_ensemble.observability.models import ResultRow, Snapshot, parse_trace

# Stand-in for the evaluation lane: its real runner output must replace this file.


def _events() -> Iterator[TraceEvent]:
    proposed = sha256(b"greedy action").hexdigest()
    safe = sha256(b"safe action").hexdigest()
    for step in range(1, 21):
        rejected = step == 7
        greedy_id = f"greedy-{step}"
        yield Route(kind="route", step=step, regime="stressed", rho_max=0.9, gate="wide")
        yield Propose(
            kind="propose", step=step, agent_id="greedy", confidence=0.7,
            rationale=None, proposal_id=greedy_id, action_digest=proposed,
        )
        yield Verify(
            kind="verify", step=step, agent_id="greedy", sim_rho_max=1.1 if rejected else 0.8,
            sim_done=False, sim_exception_count=0, verdict="REJECT" if rejected else "PASS",
            proposal_id=greedy_id, action_digest=proposed,
        )
        if rejected:
            safe_id = f"safe-{step}"
            yield Propose(
                kind="propose", step=step, agent_id="safe", confidence=None,
                rationale="veto", proposal_id=safe_id, action_digest=safe,
            )
            yield Verify(
                kind="verify", step=step, agent_id="safe", sim_rho_max=None,
                sim_done=False, sim_exception_count=0, verdict="PASS",
                proposal_id=safe_id, action_digest=safe,
            )
            yield Fallback(
                kind="fallback", step=step, from_agent="greedy", to_agent="safe", reason="overload",
            )
            yield Commit(
                kind="commit", step=step, agent_id="safe", arbitrator="rule",
                proposal_id=safe_id, action_digest=safe,
            )
        else:
            yield Commit(
                kind="commit", step=step, agent_id="greedy", arbitrator="rule",
                proposal_id=greedy_id, action_digest=proposed,
            )


def _write(directory: Path, events: Sequence[TraceEvent], result: ResultRow) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    writer = TraceWriter(directory / "trace.jsonl")
    for event in events:
        writer.write(event)
    _ = (directory / "result.json").write_text(
        result.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )
    return directory / "trace.jsonl"


TOKEN: str = "seam-instructor"


def main() -> None:
    os.environ["COLLECTOR_TOKEN"] = TOKEN
    events = tuple(_events())
    result = ResultRow(
        team="seam-demo", rung="r1", strategy="ensemble", agent_ids=["greedy", "safe"],
        battery_id="synthetic-battery", manifest_digest=sha256(b"synthetic manifest").hexdigest(),
        prediction_digest=sha256(b"synthetic predictions").hexdigest(), mean=0.85, worst=0.8,
        per_scenario={"calm": 0.9, "stressed": 0.8},
        created_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
    )
    directory = Path(__file__).resolve().parent / "seam_artifact"
    trace_file = _write(directory, events, result)

    with TemporaryDirectory() as state_dir, make_server(
        "127.0.0.1", 0, Path(state_dir), TokenPolicy(teams={}, instructor=TOKEN)
    ) as server:
        worker = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01})
        worker.start()
        try:
            url = f"http://127.0.0.1:{server.server_port}"
            post_result(result, url)
            post_trace(result.team, parse_trace(trace_file.read_bytes()), url)
            headers = {"Authorization": f"Bearer {TOKEN}"}
            with closing(HTTPConnection("127.0.0.1", server.server_port, timeout=5)) as connection:
                connection.request("GET", "/state.json", headers=headers)
                with connection.getresponse() as response:
                    assert response.status == 200
                    assert Snapshot.model_validate_json(response.read()).results == (result,)
                connection.request("GET", f"/teams/{result.team}/trace", headers=headers)
                with connection.getresponse() as response:
                    assert response.status == 200
                    page = response.read()
                    assert page.count(b"<td>commit</td>") == 20
                    assert page.count(b"<td>fallback</td>") == 1
        finally:
            server.shutdown()
            worker.join()
    print(f"Collector accepted both seam artifacts: {directory}")


if __name__ == "__main__":
    main()
