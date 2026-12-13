"""Baseline agent that greedily searches a small set of topology changes.

Grid2Op's `TopologyGreedy` simulates every unitary topology (72,974 actions and
131 s for the first step on the 118-substation workshop grid). This baseline keeps
the search to a handful of candidates so a workshop step stays under a second.
"""

from typing import Final

import numpy as np
from grid2op.Action import ActionSpace, BaseAction
from grid2op.Exceptions import AmbiguousAction, IllegalAction
from grid2op.Observation import BaseObservation

from grid_ensemble.agents.regime import regime_for
from grid_ensemble.contract.agent import Emitter, GridAgent, emitting

MAX_LINES: Final = 5
_OBJECT_BUS: Final = (
    ("loads_id", "load_bus"),
    ("generators_id", "gen_bus"),
    ("lines_or_id", "line_or_bus"),
    ("lines_ex_id", "line_ex_bus"),
    ("storages_id", "storage_bus"),
)


def _line_ids(obs: BaseObservation) -> list[int]:
    """Reconnectable disconnected lines first, then the most loaded connected lines."""
    rho = np.where(obs.line_status, obs.rho, -1.0)
    reconnectable = np.where(~obs.line_status & (obs.time_before_cooldown_line == 0))[0]
    loaded = np.argsort(rho)[::-1]
    chosen = [int(line) for line in reconnectable][:MAX_LINES]
    room = MAX_LINES - len(chosen)
    return chosen + [int(line) for line in loaded if line not in chosen][:room]


def _split_ids(obs: BaseObservation, sub_id: int) -> list[tuple[str, int]]:
    """`(object key, object id)` of each object that can move to bus 2 at `sub_id`.

    Empty when the substation is in cooldown, has fewer than two objects, or is
    already split over two buses.
    """
    if obs.time_before_cooldown_sub[sub_id] != 0:
        return []
    objects = obs.get_obj_connect_to(substation_id=sub_id)
    found: list[tuple[str, int]] = []
    buses: list[int] = []
    for objects_key, bus_key in _OBJECT_BUS:
        for obj in objects[objects_key]:
            found.append((objects_key, int(obj)))
            buses.append(int(getattr(obs, bus_key)[obj]))
    if len(found) < 2 or any(bus != 1 for bus in buses):
        return []
    return found


def _candidates(action_space: ActionSpace, obs: BaseObservation) -> list[BaseAction]:
    """Line switches on the selected lines, then one two-bus split per element at their ends."""
    lines = _line_ids(obs)
    candidates = [
        action_space({"set_line_status": [(line, -1 if obs.line_status[line] else 1)]})
        for line in lines
    ]
    subs = {
        int(sub)
        for line in lines
        for sub in (obs.line_or_to_subid[line], obs.line_ex_to_subid[line])
    }
    for sub_id in sorted(subs):
        candidates += [
            action_space({"set_bus": {key: [(obj, 2)]}})
            for key, obj in _split_ids(obs, sub_id)
        ]
    return candidates


class GreedyTopologyAgent(GridAgent[BaseObservation, BaseAction]):
    """Offer the simulated-best of a few line switches and two-bus splits.

    The lines are the `MAX_LINES` most loaded connected lines (reconnectable
    disconnected lines come first). Candidates are one switch per selected line and,
    at the substations at both ends of those lines, one bus-2 move per element.
    """

    agent_id: str = "greedy_topology"

    def __new__(cls, action_space: ActionSpace) -> "GreedyTopologyAgent":
        """Match `__init__` so static checkers see one constructor shape."""
        return super().__new__(cls)

    _action_space: ActionSpace

    def __init__(self, action_space: ActionSpace) -> None:
        self._action_space = action_space

    @emitting
    def propose(
        self, obs: BaseObservation, base_action: BaseAction, reward: float,
        emit: Emitter[BaseAction],
    ) -> None:
        best, best_reward = base_action, -np.inf
        for candidate in _candidates(self._action_space, obs):
            try:
                _, sim_reward, done, _ = obs.simulate(candidate)
            except (AmbiguousAction, IllegalAction):
                continue
            if not done and sim_reward > best_reward:
                best, best_reward = candidate, sim_reward
        emit(best, regime_for(obs))
