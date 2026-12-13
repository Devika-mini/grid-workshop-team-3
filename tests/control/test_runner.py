"""R0: one agent, verified and committed, and its trace is well ordered."""

from grid_ensemble.agents.do_nothing import DoNothingAgent
from grid_ensemble.contract import TraceEvent, validate_trace
from grid_ensemble.control.context import Controller
from grid_ensemble.control.runner import SingleAgentRunner
from grid_ensemble.env import make_env
from grid_ensemble.eval.limits import Limits

STEPS = 5


def test_single_agent_runner_trace_passes_validate_trace_on_development_copy() -> None:
    events: list[TraceEvent] = []
    runner = SingleAgentRunner()
    with make_env() as env:
        obs = env.reset()
        controller = Controller([DoNothingAgent()], Limits(), runner.orchestrator_id)
        for step in range(1, STEPS + 1):
            ctx = controller.begin(step, obs, 0.0, env.action_space())
            action = runner.act(obs, 0.0, False, ctx)
            controller.finish(action)
            events.extend(controller.events)
            obs, _, done, _ = env.step(action)
            if done:
                break
    assert validate_trace(events) == []
    assert [event.kind for event in events].count("commit") >= 1
    assert events[0].kind == "route"
