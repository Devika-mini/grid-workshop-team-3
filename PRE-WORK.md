# Pre-work - students

Read this before 15 December 2026. The room has no time for installs or account setup. If something here fails, tell the instructor early, not on the morning.

## Checklist

| # | Item | Done when | Notes |
|---|---|---|---|
| 1 | A laptop that can run the dev battery | `uv sync` and `make preflight` succeed, and `uv run pytest orchestrators -q` shows R0 passing and the five unimplemented rungs reporting "not implemented" | That pytest output is the expected output: 1 passed and 5 failed by design, because R1–R5 are not built yet. The handoff note gives the measured install time, disk and peak RAM from the dev machine. Windows and macOS laptops are unverified in the build, so test yours. The 120 s dev-battery figure is a dev-machine measurement, not a promise about your laptop |
| 2 | One working coding agent per team, with its own account | By **5 December**, your team confirms that at least one member has a coding agent that answers one real prompt: create a file, run a command, show the output | Claude Code, Codex, OpenCode or similar. A free trial that expires before 15 December does not count. The instructor re-checks this at the 8 December pilot |
| 3 | The adapter brief done with your coding agent | Your policy implements the `GridAgent` contract and produces a `Proposal`, or you have chosen a supplied baseline | The agent does the adapter work from the brief. Do not hand-code it. If your policy does not port, use a supplied baseline: do-nothing, greedy topology, or the LJN heuristic. That is a supported path, not a failure |
| 4 | A policy that ports, or a supplied baseline | One of the two runs a short episode through the contract on your machine | Bring the policy file and any weights. If the weights are large, check the disk number in the handoff note first |
| 5 | The archive and its checksum | The archive unpacks and the sha256 matches the published checksum | Do not plan to download it in the room. Bring the file |
| 6 | You have read the session guide | You can say what Core is (R0, R1, R2, RT) and what a rung is | Ten minutes of reading saves twenty minutes of confusion |
| 7 | Charger, and a network path that is not the room Wi-Fi alone | Your laptop survives two hours without a socket, or you have a charger | If the day runs on laptops, the collector may be on the operator's machine. Test that you can reach it when you arrive |

## If item 1 fails

A team whose laptop cannot run the dev battery does RT and TA on another team's traces instead of R0 to R2. That is a full path through the day. Tell the instructor before 15 December so the pairing is ready.

## If item 2 fails

Tell the instructor immediately. A team without a working coding agent cannot do R0 to R5. The fallback is the same: RT and TA on another team's traces, plus the written answers.

## Hints and mastery

If the lab assistant gives you a hint, that rung is recorded and shown on the leaderboard as **"hinted, not mastered"**, whatever your check says. The assistant tells you this before it answers. Ask for help when you are stuck; the flag is for the debrief, not a penalty.

## Getting help on the day

Questions go in as GitHub issues on your team repo (use the issue form). The lab assistant replies with pointers and questions, not solutions; any hint marks that rung as hinted, not mastered. Dashboard announcements and the TA in the room are the fallback.

## What to bring on the day

- The laptop, charged, with the archive already unpacked.
- The coding agent, logged in, with one successful prompt behind it.
- Your policy or your chosen baseline.
- The session guide, on paper or on the laptop.
- Nothing else. The briefs are in the archive.
