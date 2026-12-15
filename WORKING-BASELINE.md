# Working baseline

This package records a verified working state of the starter kit: which rungs
pass, what was broken, and the exact commands to reproduce each result. It was
produced for teams that are stuck: apply this baseline (or read it), then keep
going from a green board.

Verified results (from this directory, with `uv run`):

| Check | Before | After |
|---|---|---|
| `make rung R0` | pass | pass (regression-checked) |
| `make rung RT` | **fail** (exit 1) | **pass** |
| `make rung R1` | not implemented (no `orchestrators/r1_regime.py`) | **pass** with `orchestrators/reference_r1.py` copied to `orchestrators/r1_regime.py` |

## Commands per rung

Run everything from this directory (the one containing the `Makefile`).

```sh
uv sync          # once, on a Linux laptop (see INSTALL-MEASUREMENTS.md)

make rung R0     # do-nothing baseline; writes build/rungs/r0/
make rung RT     # seam reading + dev-chronic replay; writes build/rungs/rt/

# R1: use the shipped reference router, or write your own
cp orchestrators/reference_r1.py orchestrators/r1_regime.py
make rung R1     # writes build/rungs/r1/; remove the copy again if you replace it
```

`make rung RT` takes `TRACE`/`AGENT_ID` only for the MK/TA day checks; plain
`make rung RT` is all RT needs.

## What was broken, and what this package fixes

### RT — the seam artifact and the tagging test

`make rung RT` failed because:

1. `grid_ensemble/day_checks.py` tested `all("scenario" in record ...)`, so a
   record with `"scenario": null` (key present, value null) counted as
   *tagged*. The shipped seam artifact — the synthetic reading example written
   by `grid_ensemble/observability/make_seam_artifact.py` — has a null
   scenario on all 83 lines, so the check then coerced `None` into the string
   `"None"`, matched nothing, and returned False.
2. The seam artifact itself carried `"scenario": null` on every line, which is
   neither a tagged record nor the "no `scenario` field" reading example that
   `tasks/core/RT.md` describes.

Fixes, on both sides:

- `grid_ensemble/day_checks.py:20-22` — the check now treats a null *or*
  absent `scenario` as untagged, i.e. the reading-example path of the RT
  brief ("If the seam has no `scenario` field, it is a reading example, not a
  record of that replay").
- `grid_ensemble/observability/seam_artifact/trace.jsonl` — the null
  `scenario` keys were stripped from all 83 lines, so the shipped artifact is
  literally the untagged reading example the brief describes.

**Interpretation chosen:** the seam stays an *untagged reading example*, per
the RT brief. A tagged comparison cannot pass anyway: `replay[:len(seam)] ==
seam` compares full records, and `proposal_id` is a fresh `uuid4().hex` on
every run (see `grid_ensemble/contract/proposal.py`), so a trace copied from
one run never equals another run's replay. Tagging the artifact would make RT
unpassable; the check accepts the null form as well, so a regenerated stand-in
(with `"scenario": null`) still passes.

Note: `make check` copies real R0 artifacts over the seam directory
(`grid_ensemble/eval/check.py::_seam`). After doing that the seam is tagged
and `make rung RT` will fail again until the stand-in is restored
(`uv run python -m grid_ensemble.observability.make_seam_artifact`, or re-apply
this patch's untagged trace).

### LJN baselines — dev-grid only

The vendored LJN agents (`grid_ensemble/agents/ljn_heuristic.py`,
`ljn_toponn.py`) are dev-grid-only: their npz assets encode 1605-dim action
vectors while the battery grid action space is 1583-dim, so building them on
`make_battery_env()` asserts. Use `DoNothingAgent` and
`GreedyTopologyAgent` on the battery grid. See
`grid_ensemble/agents/README.md` (new in this package).

### R1 — reference router

`orchestrators/reference_r1.py` (new in this package) is a minimal,
commented regime router that satisfies the R1 check
(`grid_ensemble/rungs.py::_check_routes`): one `route` per step with the
brief's ordered rules (n-1 / danger / safe), one proposal from the selected
agent only, verify-then-commit with a fallback on REJECT. It was verified by
copying it to `orchestrators/r1_regime.py` and running `make rung R1`
(passed; trace kept under `build/rungs/r1/`).

## Artifact and push flow

Once per team:

```sh
make setup TEAM=team-N     # writes gitignored .env with COLLECTOR_TEAM
```

Per rung, the ledger path is:

1. **Predict** (write-once, never overwritten):
   ```sh
   make predict R=R1 MEAN=<predicted mean> WORST=<predicted worst>
   # -> eval/predictions/team-N-R1.json
   ```
2. **Run** the rung check (`make rung R1`) — local artifacts under
   `build/rungs/r1/` (`trace.jsonl`, `result.json`, `scores.json`).
3. **Record + push** the scored run:
   ```sh
   uv run python -m grid_ensemble.eval.run \
       --battery dev --prediction eval/predictions/team-N-R1.json --out-dir eval-runs
   # -> eval-runs/team-N-dev/{trace.jsonl,result.json,scores.json}
   ```
   With git transport (the default) this commits the prediction file and every
   file under the run directory and pushes the current branch; the leaderboard
   ingests from your team repo. Add `--no-post` to keep one run local and push
   it later. A rung push therefore needs: `eval/predictions/<team>-<R>.json`
   plus the three files in `eval-runs/<team>-<dev>/`.

RT and the day checks (MK/TA) write only under `build/` (gitignored); they are
reading exercises and are not pushed.
