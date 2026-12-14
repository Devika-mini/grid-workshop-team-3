"""Generate an immutable prediction file for one team/rung.

    uv run python -m grid_ensemble.eval.predict_cli --rung R1 --mean 40 --worst -10

Predictions are write-once (the harness refuses to overwrite them); this is
the command students run instead of hand-writing JSON.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from grid_ensemble.eval.predictions import PredictionError, write_prediction
from grid_ensemble.observability.config import load_config


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rung", required=True, help="R0, R1, R2, ...")
    parser.add_argument("--mean", required=True, type=float, help="predicted mean score")
    parser.add_argument("--worst", required=True, type=float, help="predicted worst-case score")
    parser.add_argument("--team", default=None, help="defaults to the configured COLLECTOR_TEAM")
    parser.add_argument("--battery", default="dev")
    parser.add_argument("--note", default="")
    args = parser.parse_args(argv if argv is not None else sys.argv[1:])

    config = load_config()
    team = args.team or (config[2] if config else "")
    if not team:
        raise SystemExit("--team is required, or run `make setup` once with COLLECTOR_TEAM")

    target = Path("eval/predictions") / f"{team}-{args.rung}.json"
    try:
        write_prediction(target, team, args.rung, args.battery, args.mean, args.worst, args.note)
    except PredictionError as error:
        raise SystemExit(f"{error}\nPredictions are immutable; this rung was already predicted.") from error
    print(f"prediction sealed: {target} (mean={args.mean}, worst={args.worst})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
