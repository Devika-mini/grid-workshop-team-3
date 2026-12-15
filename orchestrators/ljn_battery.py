"""Run the shipped LJN policy with the battery's alert-free action space."""

from __future__ import annotations

from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from grid2op.Environment import Environment

from grid_ensemble.agents.ljn.LJNAgent import LJNAgent
from grid_ensemble.agents.ljn_heuristic import LJN_PATH, LJNHeuristicAgent


class BatteryLJNAgent(LJNHeuristicAgent):
    """Adapt unused alert coordinates without changing LJN's topology actions."""

    def __init__(self, env: Environment) -> None:
        # LJN loads the vectors during construction; no temporary file is needed
        # after this constructor returns. Its emitted proposals retain its id.
        with TemporaryDirectory(prefix="ljn-battery-") as temporary:
            paths = [
                self._compatible_asset(env, name, Path(temporary))
                for name in ("action_12_unsafe.npz", "action_N1_unsafe.npz")
            ]
            self._ljn = LJNAgent(
                env.action_space, env,
                action_space_unsafe=paths[0], action_space_n1_unsafe=paths[1],
            )

    @staticmethod
    def _compatible_asset(env: Environment, name: str, directory: Path) -> str:
        source = LJN_PATH / "assets" / name
        with np.load(source, allow_pickle=False) as data:
            vectors = data["action_space"]
            size = env.action_space.size()
            if vectors.shape[1] == size:
                return str(source)
            action = env.action_space()
            if (
                size != 1583 or vectors.shape[1] != 1605
                or action.attr_list_vect[-1] != "_raise_alert"
                or action._raise_alert.size != 0
                or np.any(vectors[:, size:] != 0)
            ):
                raise ValueError(f"cannot adapt {name} to this grid's action space")
            target = directory / name
            np.savez_compressed(target, action_space=vectors[:, :size], counts=data["counts"])
        return str(target)
