# R1–R4 implementation and validation

> **Update (7drien, 15 Dec 2026):** R1–R4 now all pass on Linux / Python 3.12.
> R3 was redesigned (see DECISIONS.md, third revision) and R4 now strictly
> improves on it: R3 `game_over` at step 18, R4 truncated at 60 with 31
> fallbacks. The sections below describe the earlier macOS run and its R4 blocker,
> kept for the record. RT's answer is in `RT.md`; `make rung RT` passes on main
> since the instructor's working baseline (#10).

R1, R2 and R3 pass their prescribed rung checks. R4 implements verified switching
but is **not complete under the brief's survival requirement**: R3 already reaches
the 60-step cap, and R4 reaches the same cap. No evaluator, task brief, existing
test, source agent or source asset was changed to obtain these results.

## Policies

| Rung | Policy |
| --- | --- |
| R1 | Route using the brief's strict 0.90/0.99 thresholds and disconnected-line priority. Ask only do-nothing in safe or LJN in danger/n-1; restore the original agent list even if collection fails. |
| R2 | Collect greedy topology and do-nothing; rank finite confidence descending, missing/non-finite confidence last, ties in agent order. Verify the winner before committing, or use an explicit emergency veto. |
| R3 | Collect line relief and greedy topology, verify each exactly once, then choose the highest-ranked passing proposal. Veto only if no-change was not among the rejected actions. |
| R4 | Retain R3's primary agents and add LJN last. Try ranked proposals in order. Record a non-emergency switch when a rejected preferred proposal is replaced by a verified alternative. |

Line relief reconnects the first available disconnected line, avoiding an
imminent maintenance outage, or opens the most loaded available connected line.
It is a deliberately simple policy, not a claim of optimal grid control.

The battery action space omits 22 alert coordinates present in the shipped LJN
assets. `ljn_battery.py` adapts temporary copies only when all those coordinates
are zero, preserves every topology coordinate and count, and retains the shipped
agent's ID and regime labels. Active alert data or an unexpected layout fails
explicitly. The original files remain untouched.

## Checks run

Environment: macOS ARM64, Python 3.14.3, dependencies from `uv sync`.

- `make rung R1`, `make rung R2`, `make rung R3`: pass.
- `make rung R4`: fails solely on `R4 survived 60; R3 survived 60`.
- `uv run pytest tests orchestrators -q`: 153 passed, one failed (R4). Four additional line-relief cases were added afterward and included in the targeted run below.
- `uv run pytest tests/control/test_orchestrators.py tests/control/test_ljn_battery.py -q`: 27 passed, including routing boundaries/disconnections, collection restoration on exceptions, confidence ties/missing values, rejected actions, veto legality, duplicate proposals, verification budgets, recovery switches, line cooldowns/maintenance and asset conversion.
- `uv run python -m grid_ensemble.eval.check`: pass; the golden run and collector seam match.
- `bash checks/check-discipline.sh`: pass.

Collector tests require permission to bind a local server; they were run outside
the restricted execution sandbox. They do not submit results to an external
collector. Rung checks use the repository's existing golden prediction fixture;
the prediction and result publishing workflow was not changed.

## Trace evidence

Local traces and scores are under the ignored `build/rungs/r1/` through
`build/rungs/r4/` directories. R4 artifacts were retained from the failing pytest
run; their presence does not indicate that its rung check passed. All four runs
use `2035-01-15_8`, seed 0, and a 60-step cap; each records 60 steps and a truncated
outcome, not a completed 2017-step scenario.

- R1: match a route, its sole proposal and the passing verify/commit at the same step. A disconnected line can produce n-1 even at low rho.
- R2 step 4: both confidence values are missing, so greedy topology wins by agent order. Its passing action fingerprint starts `ac835f57b9cce443`, and exactly one commit matches it.
- R3 step 5: both proposals are rejected, followed by an explicit emergency no-change veto. The veto is not presented as a verified passing proposal.
- R4 step 6: line relief is rejected at simulated rho 1.11108. Greedy topology passes at 0.88784; a switch from line relief precedes a commit with the same fingerprint (`7f16d672beda98f40`). Further switches occur at step 42 to LJN and step 47 to greedy topology.

## Supplemental experiment and remaining blocker

A separate comparison extended both policies to 300 steps on the same first
scenario and seed, with fresh predictions written before either run. R3 refused
an unsafe veto at step 88; R4 refused one at step 93. These are control errors,
not completed or scored survival comparisons, so they do not establish an R4
pass. The local report is
`build/recovery/20261215T085618144145Z/comparison.json`.

The prescribed R4 check cannot show strict improvement over this R3 policy within
60 steps. Resolving that evaluation limitation requires a separate decision about
the assessment scenario or horizon; reducing R3's capability to manufacture a
passing comparison would invalidate the result. Independent review is still
required before merging this work.
