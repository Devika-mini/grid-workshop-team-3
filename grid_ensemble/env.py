"""Grid2Op 1.12.6 workshop environment: 118 substations and 186 lines.

Backend: LightSimBackend, or grid2op's default pandapower backend when
lightsim2grid cannot be imported. Data: bundled with the package, not
downloaded (3.9 MiB at grid2op/data/l2rpn_idf_2023).
"""

from typing import Final

import grid2op
from grid2op.Environment import Environment

ENV_NAME: Final = "l2rpn_idf_2023"


def make_env() -> Environment:
    """Open the bundled workshop grid; the caller owns the environment."""
    try:
        from lightsim2grid import LightSimBackend
    except ImportError:
        return grid2op.make(ENV_NAME, test=True)
    return grid2op.make(ENV_NAME, test=True, backend=LightSimBackend())
