"""`Context.verify` enforces the per-step simulate budget."""

import pytest
from grid2op.Action import BaseAction

from grid_ensemble.agents.do_nothing import DoNothingAgent
from grid_ensemble.contract import Proposal
from grid_ensemble.control.context import Context, Controller
from grid_ensemble.control.errors import SimulateBudgetExceeded
from grid_ensemble.env import make_env
from grid_ensemble.eval.limits import Limits


def test_simulate_budget_raises_when_exceeded() -> None:
    with make_env() as env:
        obs = env.reset()
        controller = Controller([DoNothingAgent()], Limits(simulate_per_step=1), "single")
        ctx: Context = controller.begin(1, obs, 0.0, env.action_space())
        proposals: list[Proposal[BaseAction]] = ctx.collect(1)
        assert ctx.verify(proposals[0]) in {"PASS", "REJECT"}
        with pytest.raises(SimulateBudgetExceeded):
            _ = ctx.verify(proposals[0])
