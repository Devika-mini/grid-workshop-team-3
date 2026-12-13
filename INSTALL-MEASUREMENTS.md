# Install and preflight measurements

Machine: Linux x86_64 (Python 3.13.12, uv 0.10.10). Windows and macOS laptops are unverified.

Pins installed: `grid2op==1.12.6`, `lightsim2grid==1.3.1`.

| Measurement | Value |
|---|---|
| `rm -rf .venv && uv sync` wall time (cold cache) | 20.43 s, exit 0 |
| `.venv` size after `uv sync` | 361,168,896 bytes (344 MiB) |
| Environment data | three copies exist, see "Grid data" below; the preflight needs only the 3.9 MB copy bundled in the `grid2op` wheel |
| `make preflight` wall time | 2.17 s (1.04 s measured inside the script), exit 0 |
| `make preflight` peak RSS | 228,540 kB (223 MiB) |

The cold-cache figure forces re-downloads (`UV_NO_CACHE=1`); a warm uv cache syncs faster.

`make preflight` prints `l2rpn_idf_2023 | LightSimBackend | 118 substations, 186 lines | steps=5 | regime='safe'`.

## Known cost of the shipped greedy baseline

The shipped `GreedyTopologyAgent` in `grid_ensemble/agents/greedy_topology.py` is deliberately
constrained: it simulates at most five line switches and the splits at their end substations, not the
full unitary action space. Its test in `tests/test_env.py` runs on the workshop grid
(`l2rpn_idf_2023`, 118 substations, 186 lines) and asserts the first proposal takes under 1.0 s.

For honesty: the unconstrained grid2op `TopologyGreedy` agent simulates every unitary topology,
72,974 actions, and took 131 s for the first step on this grid (7.5 s on the 14-substation
`l2rpn_case14_sandbox`). That is why it is not shipped; do not expect the shipped agent to match
that search.

## Grid data

There are three copies of the Île-de-France 2023 grid, and they are not interchangeable.

| Copy | Where | Size | Weekly scenarios | Use |
|---|---|---|---|---|
| Bundled development copy | inside the `grid2op` package | 3.9 MB | 2 | preflight only |
| Workshop battery | a fixed subset shipped inside the learner archive | to be measured when built | a fixed subset | every run and the leaderboard |
| Official competition dataset | downloaded by `grid2op.make("l2rpn_idf_2023")` from the competition server | 5.0 GB archive plus 5.1 GB unpacked | 832 | optional; teams that already have it may point to it |

The official dataset is not a requirement. The library itself warns that the development copy is "not intended for training agents", which is why it is never used for scoring. One weekly scenario is about 6.6 MB, so a battery of fifteen scenarios is about 100 MB.

Measured on the official dataset with `LightSimBackend`: 2017 steps per weekly scenario, about 0.7 ms per step and about 3 ms per `simulate` call without a topology search.

## Battery timing

`SingleAgentRunner` with the do-nothing agent over the `dev` battery (3 scenarios, ending in a
game over after 93, 209 and 108 steps) took **4.44 s** wall time on this machine, including
opening the battery with `LightSimBackend`, the 3 runs, and writing `trace.jsonl`,
`result.json` and `scores.json`. Target: at most 120 s. The built battery is 98,479,332 bytes
(15 scenarios: `dev` 3, `full` 12).

## Docker image

`grid-ensembles-starter:local`, built with Docker 29.10.0 on this machine from the `python:3.12-slim` image.

| Measurement | Value |
|---|---|
| Image size | 1.84 GB reported by Docker (1,841,392,980 bytes; 5.79 GB before `torch` was resolved from the PyTorch CPU index) |
| `docker build --no-cache` wall time | 80.56 s, exit 0 |
| `docker run --rm grid-ensembles-starter:local make preflight` wall time | 3.42 s (1.198 s measured inside the script), exit 0 |
