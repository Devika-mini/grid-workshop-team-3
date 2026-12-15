# Agents shipped in this kit

## LJN baselines are dev-grid-only

The vendored LJN agents — `ljn_heuristic.py` and `ljn_toponn.py` (code and npz
assets under `agents/ljn/`) — were trained for the bundled *development* grid
(the `l2rpn_idf_2023` copy inside the `grid2op` wheel, used by
`make preflight`). Their npz action assets encode **1605-dimensional** action
vectors, while the *battery* grid built by `make_battery_env()` (the grid every
rung and the leaderboard run, `data/battery/`) has a **1583-dimensional** action
space. Constructing either LJN agent with the battery environment asserts
during `make_agent_challenge` / `make_agent_topoNN`.

Do **not** regenerate the LJN assets to force a match — they are heavy and
out of scope for the session.

On the battery grid, use the shipped baselines instead:

- `DoNothingAgent` (`agents/do_nothing.py`) — proposes the base action.
- `GreedyTopologyAgent` (`agents/greedy_topology.py`) — a small, fast search
  over line switches and two-bus splits; construct it with
  `GreedyTopologyAgent(env.action_space)`.

The LJN agents remain usable for reading and experimentation on the dev grid
only.
