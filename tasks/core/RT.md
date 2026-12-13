# RT · Core — Read a passing check in a losing run

`simulate` checks one step of feasibility, not whether the action is good. A chronic is a fixed grid scenario; passing a check at one step does not mean the policy will survive the chronic.

**Task.** Build nothing. Read the supplied [seam trace](../../grid_ensemble/observability/seam_artifact/trace.jsonl) and [result](../../grid_ensemble/observability/seam_artifact/result.json). They only cover 20 steps. Replay the first dev chronic to see how it ends. Write a short answer naming a step in the supplied trace where every `verify` passed and a passing step in the replay before its blackout. If the seam has no `scenario` field, it is a reading example, not a record of that replay. Explain why a pass and a later blackout are compatible.

**Check:** `make rung RT`, then have your reviewer compare both cited step IDs with the files; if the check fails, it is not done.

**Trace.** Read the verdicts for your chosen step, not just the last event. Use the replay's `scores.json` to distinguish a blackout (`game_over`) from a run that merely stopped at a step limit.
