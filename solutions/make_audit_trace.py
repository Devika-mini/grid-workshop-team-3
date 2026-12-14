from collections.abc import Callable
from pathlib import Path
from tempfile import TemporaryDirectory

from grid_ensemble.rungs import Rung, check_rung
from solutions.planted_faults import (
    DISCONNECTED_ROUTE,
    INVERTED,
    MISSING_VERIFY,
    UNVERIFIED_FALLBACK,
    ignore_disconnected_line,
    invert_confidence,
    remove_verify,
    skip_to_unverified,
)


def main() -> None:
    directory = Path(__file__).resolve().parent / "audit"
    directory.mkdir(exist_ok=True)
    with TemporaryDirectory(prefix="run-", dir=directory) as scratch:
        out = Path(scratch)
        cases: tuple[tuple[Rung, str, Callable[[Path], None]], ...] = (
            ("R1", DISCONNECTED_ROUTE, ignore_disconnected_line),
            ("R2", INVERTED, invert_confidence),
            ("R3", MISSING_VERIFY, remove_verify),
            ("R4", UNVERIFIED_FALLBACK, skip_to_unverified),
        )
        for rung, fault, plant in cases:
            artifacts = check_rung(rung, out, package="solutions")
            path = directory / f"trace_{fault}.jsonl"
            _ = path.write_bytes(artifacts.trace_path.read_bytes())
            plant(path)
            print(path.relative_to(directory.parent.parent))


if __name__ == "__main__":
    main()
