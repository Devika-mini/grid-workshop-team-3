# MK · Stretch — Share an agent across teams

Two teams can reuse an agent if they agree on how to identify and call it. An agent card records its ID, intended regime and authors so the team that uses it can credit the team that built it.

**Build.** During the session, publish a card with `id`, `regime` and `authors`, and a way for another team to import the agent. Import another team's card and agent without editing them. Run your ensemble with that agent and keep the trace.

**Check:** `make rung MK TRACE=trace.jsonl AGENT_ID=partner-id`, substituting your trace and the unchanged card's ID. Show the original partner card to the teammate who merges your PR; if the check fails, it is not done.

**Trace.** Point to a `propose` from the partner agent and check that its ID is exactly the one on the card. It need not win the step.
