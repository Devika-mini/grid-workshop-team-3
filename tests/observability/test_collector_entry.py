"""The module entry point prints its chosen port and refuses to guess one."""

import os
import subprocess
import sys
import urllib.request
from pathlib import Path

STARTER = Path(__file__).resolve().parents[2]
MODULE = "grid_ensemble.observability.collector"


def _clean_env(tmp_path: Path) -> dict[str, str]:
    environment = {**os.environ, "COLLECTOR_STATE_DIR": str(tmp_path)}
    environment.pop("COLLECTOR_HOST", None)
    environment.pop("COLLECTOR_PORT", None)
    return environment


def test_entry_point_prints_the_chosen_port_and_serves(tmp_path: Path) -> None:
    process = subprocess.Popen(
        [sys.executable, "-m", MODULE, "--host", "127.0.0.1", "--port", "0"],
        cwd=STARTER,
        env=_clean_env(tmp_path),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        assert process.stdout is not None
        line = process.stdout.readline().strip()
        assert line.isdigit(), f"expected the port on stdout, got {line!r}"
        port = int(line)
        assert 0 < port < 65536
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=5) as response:
            assert response.status == 200
            body = response.read().decode()
        assert '<meta http-equiv="refresh" content="5">' in body
    finally:
        process.terminate()
        process.wait(timeout=10)


def test_entry_point_refuses_to_default_the_port(tmp_path: Path) -> None:
    completed = subprocess.run(
        [sys.executable, "-m", MODULE, "--host", "127.0.0.1"],
        cwd=STARTER,
        env=_clean_env(tmp_path),
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert completed.returncode == 2
    assert "port" in completed.stderr


def test_entry_point_refuses_to_default_the_host(tmp_path: Path) -> None:
    completed = subprocess.run(
        [sys.executable, "-m", MODULE, "--port", "0"],
        cwd=STARTER,
        env=_clean_env(tmp_path),
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert completed.returncode == 2
    assert "host" in completed.stderr
