"""One-command preflight for students and the operator.

Student mode (default): is this clone ready to run rungs and post results?
Operator mode (`--operator`): also checks the four team repos, the results
repo, the day timers and the assistant session map.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

from grid_ensemble.observability.config import load_config

STARTER_ROOT = Path(__file__).resolve().parents[1]
TEAM_REPOS = [f"EZotoff/grid-workshop-team-{n}" for n in range(1, 5)]
RESULTS_REPO = "EZotoff/grid-workshop-results"


class Report:
    def __init__(self) -> None:
        self.failures: list[str] = []
        self.warns: list[str] = []
        self.oks: list[str] = []

    def ok(self, msg: str) -> None:
        self.oks.append(msg)
        print(f"  OK   {msg}")

    def warn(self, msg: str) -> None:
        self.warns.append(msg)
        print(f"  WARN {msg}")

    def fail(self, msg: str) -> None:
        self.failures.append(msg)
        print(f"  FAIL {msg}")


def check_python_and_grid(report: Report) -> None:
    if sys.version_info >= (3, 10):
        report.ok(f"python {sys.version_info.major}.{sys.version_info.minor}")
    else:
        report.fail(f"python 3.10+ required, found {sys.version_info.major}.{sys.version_info.minor}")
    try:
        import grid2op  # noqa: F401
        import lightsim2grid  # noqa: F401

        report.ok("grid2op and lightsim2grid import")
    except ImportError as error:
        report.fail(f"grid backend missing: {error.name}. Run `uv sync`.")


def check_battery(report: Report) -> None:
    chronics = STARTER_ROOT / "data" / "battery" / "chronics"
    count = len(list(chronics.iterdir())) if chronics.is_dir() else 0
    if count >= 15:
        report.ok(f"battery present ({count} scenarios)")
    elif count:
        report.warn(f"battery incomplete ({count}/15 scenarios); rung checks may fail")
    else:
        report.fail("battery data missing (data/battery/chronics). Re-clone or unpack the archive.")


def check_collector(report: Report) -> None:
    config = load_config()
    if config is None:
        report.warn("collector not configured — run `make setup` with the URL and token from your instructor")
        return
    url, token, team = config
    report.ok(f"collector configured for {team or 'team?'} at {url}")
    import urllib.error
    import urllib.request

    request = urllib.request.Request(
        f"{url.rstrip('/')}/state.json",
        headers={"Authorization": f"Bearer {token}"} if token else {},
    )
    try:
        with urllib.request.urlopen(request, timeout=8) as response:
            if response.status == 200:
                report.ok("collector reachable and token accepted")
    except urllib.error.HTTPError as error:
        if error.code in (401, 403):
            report.fail("collector token rejected — check COLLECTOR_TOKEN with your instructor")
        else:
            report.warn(f"collector answered HTTP {error.code}; posting may fail later")
    except OSError:
        report.warn(f"collector not reachable at {url} yet — fine before the session starts")


def run(cmd: list[str]) -> tuple[int, str]:
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=60, check=False)
    return result.returncode, (result.stdout + result.stderr).strip()


def check_operator(report: Report) -> None:
    for repo in TEAM_REPOS + [RESULTS_REPO]:
        code, out = run(["gh", "repo", "view", repo, "--json", "name", "-q", ".name"])
        if code == 0:
            report.ok(f"repo {repo} reachable")
        else:
            report.fail(f"repo {repo} not reachable via gh: {out[:120]}")
    for unit in ("grid-ta-poll.timer", "grid-results-publish.timer"):
        code, _ = run(["systemctl", "--user", "is-active", unit])
        if code == 0:
            report.ok(f"{unit} active")
        else:
            report.warn(f"{unit} not active — enable before the session (ops/README.md)")
    map_file = STARTER_ROOT.parent / "ops" / "session-map.json"
    try:
        sessions = json.loads(map_file.read_text()).get("sessions", {})
    except (FileNotFoundError, json.JSONDecodeError):
        sessions = {}
    real = {k: v for k, v in sessions.items() if "team-0" not in k}
    if len(real) >= 4:
        report.ok(f"session map has {len(real)} team sessions")
    else:
        report.warn(f"session map has {len(real)}/4 real team sessions (team-0 test entry ignored)")


def main() -> int:
    operator = "--operator" in sys.argv
    print("Grid workshop preflight" + (" (operator)" if operator else " (student)"))
    report = Report()
    check_python_and_grid(report)
    check_battery(report)
    check_collector(report)
    if operator:
        check_operator(report)
    print(f"\n{len(report.oks)} ok, {len(report.warns)} warnings, {len(report.failures)} failures")
    if report.failures:
        print("Fix the FAIL items above, or ask the instructor/TA.")
        return 1
    if report.warns:
        print("Ready, with warnings.")
    else:
        print("Ready.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
