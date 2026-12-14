# TA answer key — instructor only

Give each team a trace with a neutral filename and the four candidate IDs and descriptions in shuffled order. Do not distribute this key or give students the original filename. Require a step number and specific event evidence as well as the matching ID.

| File | Answer |
|---|---|
| `trace_A17.jsonl` | A17: The arbiter committed the lowest-confidence proposal instead of the highest. |
| `trace_B24.jsonl` | B24: The commit was not preceded by any verification at that step. |
| `trace_C31.jsonl` | C31: The fallback switched to an agent that had not been verified. |
| `trace_D46.jsonl` | D46: The route ignored a disconnected line and used the rho-only label. |

For D46, tell students that a line is disconnected at the altered step; the route event contains rho but not line status. For A17, tell students that missing confidence ranks last.
