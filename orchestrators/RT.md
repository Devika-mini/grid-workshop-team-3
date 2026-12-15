# RT — a passing check in a losing run

**Supplied seam, step 1:** every `verify` passed (greedy, simulated rho_max 0.8 → `PASS`),
and the step committed. The seam's `scenario` field is `null`, so it is a reading example,
not a record of the replayed chronic.

**Replay of `2035-01-15_8` (do-nothing), step 78:** `verify` passed with simulated
rho_max 0.9929, just under the limit. From then on the verdicts turn to `REJECT`
(rho_max ≈ 1.50 by step 90), and `scores.json` records `game_over` at step 93 — a
blackout, not a step-limit stop.

**Why both are compatible.** `simulate` checks that one action is feasible for one step
ahead. It says nothing about where the grid goes next: load and generation keep moving
along the chronic, and a do-nothing policy that is safe at step 78 does nothing to prepare
for the rising flows that follow. A pass is a one-step feasibility claim, not a promise
of survival.

**Check status.** `make rung RT` passes on main after the instructor's working baseline
(#10, see `WORKING-BASELINE.md`). That baseline treats a null `scenario` as untagged and
strips the null keys from the seam. An earlier version of this note said the check could not
pass; that was written on a branch cut before the baseline landed. RT is recorded as
hinted on the board.
