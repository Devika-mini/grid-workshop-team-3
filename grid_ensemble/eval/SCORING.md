# Scoring

Every scenario is played from its first step to the end of the scenario, to a game over,
or to a configured limit. The harness records `steps` (how many `env.step` calls were made)
and `total_steps` (the scenario's length, 2017 on the workshop battery).

## Raw score of one scenario

| Outcome | Condition | Raw score |
|---|---|---|
| `completed` | the scenario ended without a game over | `80.0` |
| `game_over` | grid2op reported an exception | `-100.0` |
| `timeout` | the wall-clock limit was reached | `-100.0` |
| `truncated` | a step limit stopped the run before the scenario ended | `-100.0 + 180.0 * steps / total_steps` |

The truncated case is the linear interpolation: `-100` at zero steps, `80` at every step
of the scenario. A run that hits the wall-clock limit is scored `-100.0` outright, exactly
like a game over, and the reference subtraction below is not applied to it.

## The do-nothing reference

The do-nothing agent (the empty grid2op action) is the zero reference. For every scenario
the harness plays a reference episode of the same scenario with the same step and time
limits, and computes its raw score `reference_raw` with the table above. The scored value
of a run is

```
scenario_score = raw_score - reference_raw
```

so the do-nothing agent scores exactly `0.0` on every scenario it plays, and a run is
measured by how much it improves on doing nothing. The only exception is a timeout, which
keeps its fixed `-100.0` score. A completing run on a scenario where
doing nothing also completes therefore scores `0.0`; a completing run on a scenario where
doing nothing ends in a game over scores `80.0 - (-100.0) = 180.0`. A game over scores
`-100.0 - reference_raw`.

When the orchestrator under test *is* rung R0 (`SingleAgentRunner`) driving the
do-nothing agent, the reference episode is the run itself, so the identity above is used
directly and every scenario scores `0.0` without replaying it.

## Battery score

`mean` is the arithmetic mean of the per-scenario scores and `worst` is their minimum.
Both are written to `result.json` and to `scores.json` next to the trace.
