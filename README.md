# Grid workshop — team 3

Public repo for team 3 of the Agentic AI power-grid workshop (15 December 2026).
Your coding agent and your teammates collaborate here, through git only:
work on branches, open pull requests, let CI and the guard keep `main` honest.

## 0. Before you arrive

Bring a laptop with git and uv installed (`curl -LsSf https://astral.sh/uv/install.sh | sh`), and your own coding agent — Claude Code, Codex, OpenCode or similar — with a working account, already able to answer one prompt. Every participant brings their own agent; you will split the rungs between them (see [COLLABORATION.md](COLLABORATION.md)).

## 1. Set up

```sh
git clone https://github.com/EZotoff/grid-workshop-team-3.git
cd grid-workshop-team-3
uv sync
make preflight          # five do-nothing steps on the bundled dev grid
```

The evaluation battery (15 weekly scenarios, ~95 MB) ships in this repo under
`data/battery/chronics/` — nothing to download or unpack. `make preflight`
uses the small grid bundled with grid2op; rung checks use the battery.

## 2. Work the rungs

1. Read [AGENTS.md](AGENTS.md) — the contract your coding agent follows — and
   [COLLABORATION.md](COLLABORATION.md) — how several agents share this repo.
2. Start at [STARTER.md](STARTER.md) and [tasks/README.md](tasks/README.md):
   one brief at a time, rung by rung, prediction before every run.
3. Branch as `<participant>/<module-slug>` (for example `alice/r2-arbiter`),
   run `bash checks/check-discipline.sh` before pushing, and open a pull
   request into `main`; a teammate who did not write it merges once CI is
   green.
4. Run once with the values from the instructor; scored runs then post to the
   leaderboard automatically:

       make setup COLLECTOR_URL=http://<host>:<port> COLLECTOR_TOKEN=<your-team-token> COLLECTOR_TEAM=team-3

Questions during the session go in as GitHub issues with your team name in
the title.
