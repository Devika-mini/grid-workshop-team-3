# Grid ensembles: task briefs

A rung is one learning step with its own check. Give your coding agent one brief at a time, agree on the behavior, then read the trace together. A trace is the ordered record of what the controller did. Run the commands from this directory's parent, next to the Makefile.

| Tier | Briefs |
|---|---|
| Core | [R0](core/R0.md), [R1](core/R1.md), [R2](core/R2.md), [RT](core/RT.md) |
| Stretch | [R3](stretch/R3.md), [R4](stretch/R4.md), [MK](stretch/MK.md), [TA](stretch/TA.md) |
| Advanced | [R5](advanced/R5.md), [Tournament](advanced/tournament.md) |

Use the [adapter brief](adapter.md) to bring your own policy. For R1–R5, expose `build(env)` in the named module under `orchestrators/`. It takes a Grid2Op `Environment` and returns an `Orchestrator` instance and a sequence of `GridAgent` instances. Use the environment to initialize agents, not to advance the episode. The evaluator owns stepping the grid. `act` must return exactly the action committed through the step context.

Before your agent writes code for R1–R4, write two one-line answers in `orchestrators/DECISIONS.md` under that rung's heading: the rule you will use, and how you would see it failing. Your reviewer reads them before the agent edits.

Run `uv run pytest orchestrators -q` to see all six runnable rungs. In a fresh copy, R0 passes and the five missing modules report `not implemented`. A successful `make rung R1` (or the corresponding rung ID) saves the trace, result and scores under `build/rungs/r1/`. Do not edit the checks to make a rung pass.
