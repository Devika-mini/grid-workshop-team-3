# Before the workshop

Read this before the session. The room has no time for installs or account setup. If something here fails, tell the instructor early.

## Checklist

| # | Item | Done when | Notes |
|---|---|---|---|
| 1 | A ready laptop | `uv sync` and `make preflight` succeed, and `uv run pytest orchestrators -q` shows R0 passing and the four unimplemented rungs reporting "not implemented" | That output is expected: 1 passed and 4 not built yet. Windows and macOS are unverified; test yours early |
| 2 | A working coding agent per participant, with its own account | Every participant's own agent answers one real prompt: create a file, run a command, show the output | Claude Code, Codex, OpenCode or similar. A trial that expires before the workshop does not count |
| 3 | The adapter brief done with your coding agent | Your policy implements the `GridAgent` contract and produces a `Proposal`, or you have chosen a supplied baseline | The agent does the adapter work from the brief; do not hand-code it. If your policy does not port, use a supplied baseline: do-nothing, greedy topology, or the LJN heuristic. That is a supported path, not a failure |
| 4 | Your own policy and weights, if you use one | A short episode runs through the contract on your machine | Bring the policy file and weights. The baselines and the battery are already in the repo |
| 5 | The team repo cloned | `git clone` of your team repo succeeds and `data/battery/chronics/` contains 15 scenarios | Everything you need is in the repo — no archive, checksum or separate download |
| 6 | The session guide read | You can say what Core is (R0, R1, R2, RT) and what a rung is | Ten minutes of reading saves twenty minutes of confusion |
| 7 | Charger and a working network path | The laptop survives two hours without a socket, or you have a charger, and you can open the collector URL from the room | Run `make setup` with the URL and token from the instructor, then check the leaderboard opens |

## If item 1 or item 2 fails

Tell the instructor. A team whose laptop cannot run the battery, or without a working coding agent, does RT and TA on another team's traces plus the written answers — a full path through the day, not a penalty. The pairing is set at the start.

## Hints and mastery

If the lab assistant gives you a hint, that rung is recorded and shown on the leaderboard as **"hinted, not mastered"**, whatever your check says. The assistant tells you this before it answers. Ask for help when you are stuck; the flag is for the debrief, not a penalty.

## Getting help on the day

Questions go in as GitHub issues on your team repo (use the issue form). The lab assistant replies with pointers and questions, not solutions; any hint marks that rung as hinted, not mastered. Dashboard announcements and the TA in the room are the fallback.

## What to bring

- The charged laptop with the team repo cloned and `make preflight` green.
- The coding agent, logged in, with one successful prompt behind it.
- Your policy and weights if you use one; otherwise use a supplied baseline from the repo.
- The session guide, on screen or on paper.
