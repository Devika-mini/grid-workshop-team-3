# Session guide: Agentic Orchestration Workshop for Power-Grid Ensembles

15 December 2026, two hours, 7–10 participants in three to four teams of two to three.

The session runs on the participants' laptops — `uv`, no Docker, every participant using their own coding-agent account — with the collector on the operator's laptop in the room. The minute ranges below are the working plan.

## Before you arrive

- A laptop with git and uv installed. If uv is missing, install it with `curl -LsSf https://astral.sh/uv/install.sh | sh`.
- Your own coding agent — Claude Code, Codex, OpenCode or similar — with a working account, already able to answer one prompt. Every participant brings their own agent; there are no shared seats.

## What this workshop is

This is a two-hour workshop where teams of two to three MSc students each use their own coding agent to build an orchestrator that routes, arbitrates and verifies across their own L2RPN models on `l2rpn_idf_2023`. Every participant arrives with their own coding agent on their own account. The team splits the rungs between their agents — one agent per module file — and each agent works on its own branch, opens a pull request (CI runs the discipline check), which a teammate who did not author it merges. Verification is the executable rung checks and the trace; nobody reads diffs line-by-line.

The teaching point is that discrete grid actions cannot be averaged, so an ensemble has to be an orchestration decision, and `observation.simulate` gives the agent a cheap one-step way to check itself. Teams choose a tier in the first minutes, produce a trace and a leaderboard row they can defend, and leave knowing which of their own design choices the numbers support.

## Session at a glance

The table below is the schedule a Core team follows. Teams that finish Core early stay in the room: they run the battery once more with a fresh prediction, or move to Stretch, and they join the debrief either way.

The facilitator runbook holds the clock for the room. Treat these ranges as the student view and the runbook as the authority.

| Time (clock) | Teams do | Artifact they produce | Leaderboard shows |
|---|---|---|---|
| 0:00–0:15 | Watch the opener | — | — |
| 0:15–0:23 | Setup: clone the team repo, run `make preflight`, send one prompt through each participant's coding agent | A passing preflight log and one agent reply per participant | A row for the team, with no rung yet |
| 0:23 | R0: write the prediction, run the supplied agent, post one row | Prediction file, result file | R0 marked per team |
| 0:35 | Checkpoint 1 | — | Digests line up |
| 0:38 | R1: build the regime router | `route` events | R1 marked per team |
| 0:53 | Checkpoint 2 | — | Regime matches the brief's thresholds |
| 0:56 | R2: two proposals, one arbiter, one commit | One step committed from two proposals | R2 marked per team, ranked by worst-case score first |
| 1:11 | Checkpoint 3 | — | Exactly one commit on that step |
| 1:14 | RT: read the supplied trace, write the answer | A written answer for RT | RT marked per team |
| 1:24 | Checkpoint 4: read the board, pick Stretch or stop | — | The Stretch rungs become visible |
| 1:27 | Stretch: R3, R4, MK or TA; a team already at R4 may take the tournament | `verify` and `fallback` events, a shared agent card, a named fault id, or a tournament result | R3, R4, MK and TA marked; cross-team imports appear |
| 1:50 | Debrief: read the board and their own traces | Three lessons, each tied to a step id | Final order; a hinted rung is shown as not mastered |
| 1:58 | Close: two sentences on what they built and what to keep | Nothing new | Final order stays on screen |

Before the session, once: run `make setup COLLECTOR_URL=http://<host>:<port> COLLECTOR_TOKEN=<your-team-token> COLLECTOR_TEAM=team-N` with the URL and token your instructor gives you. After that, every rung run posts its result and trace to the leaderboard automatically — you never export environment variables by hand.

## Tiers

| Tier | Clock | Rungs | What you have when done | Pick this if... |
|---|---|---|---|---|
| Core | 0:23–1:24 (R0, R1, R2, RT) | R0, R1, R2, RT | A prediction-to-result chain the collector accepted, a router that routes on rho, one step decided by an arbiter, and a written answer about what `simulate` cannot tell you | You are new to coding agents, or you would rather finish one tier than half-finish two |
| Stretch | 1:27–1:50, one or more of R3, R4, MK, TA | R3, R4, MK, TA | A verified commit, a fallback that survives its named scenario, or an agent card you imported or published | Core is done before 1:24; R3 and R4 need no partner, MK and TA do |
| Advanced | inside the Stretch block, and only after R4 | the cross-team tournament | A tournament placing | R4 is done and you want the full-battery comparison |

## Rungs

The IDs are fixed; the task briefs and their checks use them. A rung counts as done only when its check passes. Any hint from the lab assistant, at any level of the ladder, is recorded and marks that rung **"hinted, not mastered"**; the assistant says so before it answers. Ask when you are stuck, and know that the flag is there for the debrief, not as a penalty.

| ID | Students learn | What the agent builds | Check |
|---|---|---|---|
| R0 | Predict before you run, and score only on a frozen battery | Nothing; the team runs a supplied agent | The prediction file carries a UTC timestamp and the sha256 of the battery manifest. The result file carries the prediction's digest and a later timestamp. The collector refuses a result with no prediction digest, and one leaderboard row appears. |
| R1 | Routing by grid stress is orchestration; N-1 means the grid must survive losing any one line or transformer, and this regime is logged when a line is already disconnected or maximum rho passes 0.99 | A regime router (safe, danger, N-1) that chooses which agent acts | `route` events are present and the regime matches the rho thresholds in the brief; the `orchestrators/` diff is not empty |
| R2 | Competing proposals need an arbiter | Two or more agents proposing at a step, arbitration by confidence or vote | One step has `propose` events from at least two agent ids and exactly one `commit` |
| RT | A cheap verifier checks feasibility, not quality | Nothing; the team reads a trace | Written answer, graded against the cited step ids |
| R3 | Verify before you commit | A `simulate` call per proposal, then commit the best feasible one | Every `commit` follows a `verify`, and no rejected proposal is ever committed |
| R4 | Fall back when the first choice is infeasible | A fallback order and a safety veto | A `fallback` event appears in a named scenario, and on that scenario the episode survives longer than the R3 run did |
| MK | Teams can share orchestrator pieces (day-time only, needs another team) | A published agent card (id, regime, authors) that another team imports unmodified | A trace contains an agent id from another team's card |
| TA | Reading someone else's trace critically (day-time only, needs another team's trace) | Nothing; the team audits | Named fault id, graded by the instructor |

## How a team picks a tier in two minutes

1. Every participant has their own coding agent with its own account; a participant without one joins the trace-reading work (RT and TA) instead of writing code.
2. The default is Core, meaning R0, R1, R2 and RT. It fits inside the two hours with room for the checkpoints and the debrief.
3. Core done before 1:24 and you want the verification mechanics? Take Stretch: R3 and R4 first, then MK or TA if another team is ready.
4. Take the tournament, under Advanced, only if your team already has R4.
5. If your laptop cannot run the dev battery, do RT and TA on another team's traces instead of R0 to R2.

## Glossary

One line per term.

**action fingerprint** — the stable digest of the action a proposal or commit carries; two events refer to the same action when their fingerprints match.
**agent card** — a small published file that names an orchestrator piece by id, regime and authors, so another team can import it unmodified (the MK rung).
**agent id** — the stable identifier an agent uses in `propose` and `commit` events; it matches events within a step and identifies a cross-team import.
**arbiter** — the part of the orchestrator that picks one proposal when two or more agents propose an action at the same step.
**battery** — the fixed set of grid scenarios a run is scored on; the dev battery is for iteration and the full battery is for scoring.
**blackout** — the episode outcome where the grid reaches an unrecoverable state before the scenario ends.
**chronic** — one scripted scenario in the battery: the fixed sequence of grid states and events that one episode replays.
**coding agent** — the AI tool a participant drives (Claude Code, Codex, OpenCode or similar); each participant brings their own, and it writes one orchestrator module from the brief.
**collector** — the HTTP service that receives result rows and trace events, keeps them, and serves the leaderboard page and announcements.
**commit** — the trace event that records the single action the orchestrator actually sent to the grid at a step.
**confidence** — the optional score an agent attaches to its proposal; an arbiter may rank on it, but it is not a feasibility result.
**controller** — the object that owns a step: it records trace events, enforces limits, and offers collect, verify, commit and fallback to the orchestrator.
**dev battery** — the small frozen set of scenarios a team iterates against, at most about 2 minutes on the dev machine; the full battery is for scoring.
**episode** — one run of one chronic, from the first step to a blackout or to the end of the scenario.
**fallback** — the trace event that records switching away from a rejected or infeasible first choice.
**feasible** — an action that `simulate` accepts at the current step; feasible does not mean that the policy is good.
**full battery** — the 12-scenario frozen set used for scoring and the cross-team tournament.
**hinted, not mastered** — the leaderboard flag on a rung the lab assistant gave a hint on; any hint at any rung sets it, and the rung is not counted as mastery.
**infeasible** — an action that `simulate` rejects at the current step.
**leaderboard** — the page that ranks teams by worst-case score first, with the mean shown beside it.
**limits** — the per-step `simulate` budget and the run timeout in `limits.toml`.
**manifest digest** — the sha256 of the battery manifest, carried by both the prediction file and the result.
**marketplace** — the day-time exchange in which one team publishes an agent card and another team imports it unmodified (the MK rung).
**N-1** — the operating rule that the grid must survive losing any single line or transformer; here it is one of the three regimes.
**observation** — the Grid2Op state a step starts from: line flows, rho, topology and line status.
**orchestrator** — the component that routes, collects proposals, arbitrates, verifies and commits for a step.
**policy** — a function or model that chooses an action from an observation; the adapter wraps one as a `GridAgent`.
**prediction digest** — the sha256 of the prediction file's bytes; a result without it is refused.
**prediction file** — the file a team writes before it runs, carrying a UTC timestamp and the sha256 of the battery manifest; a result without its digest is refused.
**proposal** — what one agent returns for a step: an action, a confidence, a regime and an optional rationale.
**propose** — the trace event that records one agent's action, confidence and regime for a step.
**regime** — the stress band the grid is in at a step (safe, danger or N-1), decided from rho.
**regime routing** — the orchestrator step that reads rho and decides which agent may act at this step.
**rho** — the loading ratio of a power line, where 1 means the line is at its thermal limit; the highest rho in the observation drives regime routing, and the 0.9 and 0.99 gates are set against it.
**route** — the trace event that records the regime chosen for a step and the rho that drove it.
**rung** — one numbered learning step (R0 to R4, plus RT, MK and TA) with its own executable check; a rung counts as done only when that check passes.
**scenario** — one Grid2Op episode definition, also called a chronic; the battery is a fixed set of them.
**seed** — the fixed random seed that makes a battery run repeatable.
**simulate** — `observation.simulate(action, time_step=1)`, the environment's one-step lookahead; it checks that an action is feasible, not that the policy is good.
**step** — one decision point in an episode: one observation, one committed action and one transition.
**trace** — the ordered record of events that one team's orchestrator emitted during an episode (route, propose, verify, fallback, commit).
**trace schema** — the agreed field list for each trace event; it is both the message contract between agents and the thing students read.
**verify** — the trace event that records the outcome of one `simulate` check on a proposal.
**veto** — the emergency no-change action taken when no proposed change is acceptable; it is not a passing proposal.
**worst-case** — the lowest per-scenario score in a team's run; the leaderboard ranks on it first.
