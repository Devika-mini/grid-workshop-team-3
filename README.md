# Grid workshop — team 3

Public repo for team 3 of the Agentic AI power-grid workshop (15 December 2026).
Your coding agent and your teammates collaborate here, through git only:
work on branches, open pull requests, let CI and the guard keep `main` honest.

## Quickstart

```sh
git clone https://github.com/EZotoff/grid-workshop-team-3.git
cd grid-workshop-team-3
uv sync
make preflight          # five do-nothing steps on the bundled dev grid
```

## Battery data

The evaluation battery (15 weekly scenarios, ~95 MB) is **not** in this repo.
Download the battery archive from the course page and unpack it so that
`data/battery/chronics/…` exists here. `make preflight` works without it;
rung checks R0 and above need it.

## How to work here

1. Read [AGENTS.md](AGENTS.md) — the contract your coding agent follows.
2. Start at [STARTER.md](STARTER.md) and [tasks/README.md](tasks/README.md):
   one brief at a time, rung by rung, prediction before every run.
3. Branch as `<actor>/<task-slug>` (for example `teamN/r2-arbiter`),
   run `bash checks/check-discipline.sh` before pushing,
   open a pull request into `main`, merge with a `(#N)` reference.
4. Post every result to the workshop leaderboard with the
   `COLLECTOR_URL` and token the instructor gives you in the room.

Details: [DISCIPLINE.md](DISCIPLINE.md) · [STARTER.md](STARTER.md) ·
[INSTALL-MEASUREMENTS.md](INSTALL-MEASUREMENTS.md) · [NOTICE](NOTICE)
