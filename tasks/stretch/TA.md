# TA · Stretch — Audit another team's trace

A trace can look orderly while still recording a wrong decision. An audit links a claim about what went wrong to a specific step and to the rule the controller promised to follow.

**Task.** Build nothing. During the session, obtain the trace and fault-ID choices from the instructor. Identify the fault by its ID and cite the step and events that support your answer.

**Check:** `make rung TA TRACE=audit.jsonl`, substituting the supplied filename. Submit your answer to the instructor; the ID must match the planted one. The command only lists event order; if the check fails, it is not done.

**Trace.** Start with one step and read all of its events in order. Compare with a nearby step if you need to distinguish an unexpected decision from the team's normal rule.
