"""Write the learner archive, its checksum and the handoff note, then verify the unpacked tree."""

import hashlib
import os
import subprocess
import tarfile
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Final

INSTALL: Final = "INSTALL-MEASUREMENTS.md"
LABELS: Final = {
    "install": "wall time (cold cache)",
    "disk": "size after `uv sync`",
    "memory": "peak RSS",
}


class DistributionError(RuntimeError):
    """The archive could not be written or failed its build-machine verification."""


def _measurements(root: Path) -> dict[str, str]:
    """Read the three measured laptop values out of the install notes."""
    text = (root / INSTALL).read_text(encoding="utf-8")
    values: dict[str, str] = {}
    for key, label in LABELS.items():
        for line in text.splitlines():
            if label in line and line.lstrip().startswith("|"):
                cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
                values[key] = cells[-1]
                break
        else:
            raise DistributionError(f"{INSTALL} has no measurement row containing {label!r}")
    return values


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _public_metadata(member: tarfile.TarInfo) -> tarfile.TarInfo:
    """Keep build-machine account names out of archive headers."""
    return member.replace(uid=0, gid=0, uname="", gname="", deep=False)


def _archive(learner: Path, archive: Path, root_name: str) -> None:
    """Add the learner copy under one top-level directory, so unpacking is self-contained."""
    with tarfile.open(archive, "w:gz") as bundle:
        bundle.add(learner, arcname=root_name, filter=_public_metadata)


def _run(argv: list[str], cwd: Path) -> int:
    """Run one verification command in the unpacked tree, without a collector URL."""
    excluded = {"COLLECTOR_URL", "UV_PROJECT_ENVIRONMENT", "VIRTUAL_ENV"}
    environment = {key: value for key, value in os.environ.items() if key not in excluded}
    environment["PYTHONDONTWRITEBYTECODE"] = "1"
    return subprocess.run(argv, cwd=cwd, env=environment, check=False).returncode


def _verify(archive: Path, expected: str, root_name: str) -> dict[str, int]:
    """Unpack in a temporary directory and run the laptop path from the archive."""
    with TemporaryDirectory(prefix="dist-verify-", dir=archive.parent) as work:
        unpacked = Path(work)
        with tarfile.open(archive) as bundle:
            bundle.extractall(unpacked, filter="data")
        tree = unpacked / root_name
        if not (tree / "Makefile").is_file():
            raise DistributionError(f"the archive has no {root_name}/Makefile")
        checksum = 0 if _sha256(archive) == expected else 1
        return {
            "checksum": checksum,
            "uv sync": _run(["uv", "sync"], tree),
            "make preflight": _run(["make", "preflight"], tree),
        }


def _handoff(archive_name: str, checksum: str, measurements: dict[str, str], codes: dict[str, int]) -> str:
    lines = [
        f"# Handoff: {archive_name}", "",
        f"Archive: `{archive_name}`",
        f"SHA-256: `{checksum}`",
        f"Checksum file: `{archive_name}.sha256`", "",
        "## Laptop install", "",
        "Extract the archive, enter the top-level directory, then:", "",
        "```sh",
        "uv sync",
        "make preflight",
        "```", "",
        f"- Measured `uv sync` wall time: {measurements['install']}",
        f"- Measured disk after `uv sync`: {measurements['disk']}",
        f"- Measured peak memory for `make preflight`: {measurements['memory']}", "",
        "Windows and macOS laptops are unverified. The measurements come from a Linux x86_64 build machine.", "",
        "## Delivery channels", "",
        "1. **Course page or shared space (owner: instructor).** The instructor posts this archive on the",
        "   course page or shared space they confirm by 5 December, and confirms uploading is permitted.",
        "2. **Lab server (owner: operator).** The operator places the same archive on the lab server for",
        "   teams that cannot use the course page.", "",
        "## Collector", "",
        "The operator chooses the port and starts the collector before the session:", "",
        "```sh",
        'COLLECTOR_HOST="$chosen_host" COLLECTOR_PORT="$chosen_port" \\',
        '  COLLECTOR_STATE_DIR="$state_directory" \\',
        "  uv run python -m grid_ensemble.observability.collector",
        "```", "",
        "Teams set `COLLECTOR_URL=http://<host>:<port>` for their runs. The collector prints the bound port;",
        "the operator chooses it, it is not fixed by this package.", "",
        "## LLM endpoint", "",
        "The LLM endpoint is unverified. `llm/config.example.toml` ships with `base_url`, `model` and",
        "`auth_env` empty; R5 is off unless the 5 December decision supplies coordinates.", "",
        "## Verified on the build machine", "",
        "Run from a temporary unpacked copy of this archive:", "",
        "| Step | Exit code |", "|---|---|",
    ]
    for step, code in codes.items():
        lines.append(f"| {step} | {code} |")
    lines.extend(["", "A non-zero code above means the archive must not be distributed as is.", ""])
    return "\n".join(lines)


def main() -> int:
    """Write the dated archive, checksum and handoff, then verify the unpacked tree."""
    root = Path(__file__).resolve().parents[1]
    learner = root / "build" / "learner"
    if not (learner / "Makefile").is_file():
        raise DistributionError("build/learner is missing; run `make bundle-learner` first")
    date = datetime.now(UTC).date().isoformat()
    root_name = f"grid-ensemble-learner-{date}"
    archive_name = f"{root_name}.tar.gz"
    dist = root.parent / "dist"
    dist.mkdir(exist_ok=True)
    measurements = _measurements(root)
    with TemporaryDirectory(prefix=".staging-", dir=dist) as work:
        staging = Path(work)
        candidate = staging / archive_name
        _archive(learner, candidate, root_name)
        checksum = _sha256(candidate)
        codes = _verify(candidate, checksum, root_name)
        sidecar = staging / f"{archive_name}.sha256"
        _ = sidecar.write_text(f"{checksum}  {archive_name}\n", encoding="utf-8")
        handoff = staging / "HANDOFF.md"
        _ = handoff.write_text(_handoff(archive_name, checksum, measurements, codes), encoding="utf-8")
        archive = candidate.replace(dist / archive_name)
        _ = sidecar.replace(dist / sidecar.name)
        _ = handoff.replace(dist / handoff.name)
    print(f"{archive} ({archive.stat().st_size} bytes)")
    print(f"sha256 {checksum}")
    print("verified: " + ", ".join(f"{step}={code}" for step, code in codes.items()))
    return 0 if all(code == 0 for code in codes.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
