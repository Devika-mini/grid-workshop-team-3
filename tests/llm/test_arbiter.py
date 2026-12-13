import json
from collections.abc import Iterator
from pathlib import Path
from uuid import uuid4

import jsonschema
import pytest
from grid2op.Action import BaseAction
from grid2op.Environment import Environment
from grid2op.Observation import BaseObservation

from grid_ensemble.contract import Commit, Emitter, Fallback, GridAgent, LLMCall, TraceEvent, emitting, validate_trace
from grid_ensemble.control.context import Controller
from grid_ensemble.env import make_env
from grid_ensemble.eval.limits import load_limits
from grid_ensemble.llm import LLMClient, LLMConfig
from grid_ensemble.llm.stub import StubLLMServer, StubResponse, scripted_responses
from solutions.r5_llm_arbiter import LLMArbiter


class OfferingAgent(GridAgent[BaseObservation, BaseAction]):
    agent_id: str = "offering"

    def __new__(cls, agent_id: str, action: BaseAction, confidence: float) -> "OfferingAgent":
        return super().__new__(cls)

    def __init__(self, agent_id: str, action: BaseAction, confidence: float) -> None:
        self.agent_id = agent_id
        self.action: BaseAction = action
        self.confidence: float = confidence

    @emitting
    def propose(self, obs: BaseObservation, base_action: BaseAction, reward: float, emit: Emitter[BaseAction]) -> None:
        emit(self.action, "safe", confidence=self.confidence)


@pytest.fixture(scope="module")
def env() -> Iterator[Environment]:
    with make_env() as environment:
        yield environment


@pytest.fixture
def obs(env: Environment, monkeypatch: pytest.MonkeyPatch) -> BaseObservation:
    observation: BaseObservation = env.reset()
    observation.rho.fill(0.8)

    def simulate(_action: BaseAction) -> tuple[BaseObservation, float, bool, dict[str, list[str]]]:
        return observation, 0.0, False, {}

    monkeypatch.setattr(observation, "simulate", simulate)
    return observation


def play_step(arbiter: LLMArbiter, controller: Controller, step: int, obs: BaseObservation, idle: BaseAction) -> BaseAction:
    count = len(arbiter.llm_calls)
    ctx = controller.begin(step, obs, 0.0, idle)
    action = arbiter.act(obs, 0.0, False, ctx)
    controller.finish(action)
    events: list[TraceEvent] = list(controller.events)
    if len(arbiter.llm_calls) > count:
        before = next(i for i, event in enumerate(events) if event.kind in {"fallback", "commit"})
        events[before:before] = arbiter.llm_calls[count:]
    assert validate_trace(events) == []
    schema_dir = Path(__file__).resolve().parents[2] / "grid_ensemble" / "contract" / "schema"
    for event in events:
        if isinstance(event, (LLMCall, Fallback, Commit)):
            schema = json.loads((schema_dir / f"{event.kind}.schema.json").read_text())
            jsonschema.validate(event.model_dump(mode="json"), schema)
    return action


@pytest.mark.parametrize("agent_count", [0, 1, 2])
def test_no_model_call_without_disagreement(env: Environment, obs: BaseObservation, agent_count: int) -> None:
    agents: list[GridAgent[BaseObservation, BaseAction]] = [
        OfferingAgent(str(i), env.action_space(), 0.5) for i in range(agent_count)
    ]
    idle = env.action_space()
    with StubLLMServer() as stub:
        arbiter = LLMArbiter(LLMClient(LLMConfig(base_url=stub.base_url, model=uuid4().hex)))
        controller = Controller(agents, load_limits(), arbiter.orchestrator_id)
        action = play_step(arbiter, controller, 1, obs, idle)
        assert stub.requests == []
    assert arbiter.llm_calls == []
    assert action == idle


@pytest.mark.parametrize("reject", [False, True])
def test_disagreement_calls_model_once_and_obeys_verification(
    env: Environment, obs: BaseObservation, monkeypatch: pytest.MonkeyPatch, reject: bool,
) -> None:
    idle = env.action_space()
    selected = env.action_space({"set_line_status": [(0, -1)]})

    def simulate(action: BaseAction) -> tuple[BaseObservation, float, bool, dict[str, list[str]]]:
        return obs, 0.0, reject and action is selected, {}

    monkeypatch.setattr(obs, "simulate", simulate)
    agents: list[GridAgent[BaseObservation, BaseAction]] = [
        OfferingAgent("first", idle, 0.9), OfferingAgent("second", selected, 0.2),
    ]
    with StubLLMServer([StubResponse.completion('{"choice":"second","reason":"test"}', tokens=23)]) as stub:
        arbiter = LLMArbiter(LLMClient(LLMConfig(base_url=stub.base_url, model=uuid4().hex)))
        controller = Controller(agents, load_limits(), arbiter.orchestrator_id)
        action = play_step(arbiter, controller, 1, obs, idle)
        assert len(stub.requests) == 1
    call, = arbiter.llm_calls
    assert (call.valid, call.choice, call.tokens) == (True, "second", 23)
    assert action is (idle if reject else selected)
    assert any(event.kind == "fallback" for event in controller.events) is reject


@pytest.mark.parametrize("index, second_confidence", [(3, 0.9), (3, 0.5), (4, 0.9), (5, 0.9)])
def test_model_failure_records_invalid_call_then_fallback_and_rule_commit(
    env: Environment, obs: BaseObservation, index: int, second_confidence: float,
) -> None:
    idle = env.action_space()
    alternate = env.action_space({"set_line_status": [(0, -1)]})
    agents: list[GridAgent[BaseObservation, BaseAction]] = [
        OfferingAgent("first", idle, 0.5), OfferingAgent("second", alternate, second_confidence),
    ]
    with StubLLMServer([scripted_responses()[index]]) as stub:
        arbiter = LLMArbiter(LLMClient(LLMConfig(base_url=stub.base_url, model=uuid4().hex, timeout_s=0.15)))
        controller = Controller(agents, load_limits(), arbiter.orchestrator_id)
        action = play_step(arbiter, controller, 1, obs, idle)
    call, = arbiter.llm_calls
    assert (call.step, call.valid, call.tokens) == (1, False, None)
    fallback, commit = controller.events[-2:]
    assert isinstance(fallback, Fallback) and isinstance(commit, Commit)
    assert call.step == fallback.step == commit.step
    assert fallback.to_agent == commit.agent_id == ("first" if second_confidence == 0.5 else "second")
    assert action is (idle if second_confidence == 0.5 else alternate)


def test_call_limit_counts_failures_and_resets_for_next_episode(env: Environment, obs: BaseObservation) -> None:
    idle = env.action_space()
    alternate = env.action_space({"set_line_status": [(0, -1)]})
    agents: list[GridAgent[BaseObservation, BaseAction]] = [
        OfferingAgent("first", idle, 0.5), OfferingAgent("second", alternate, 0.8),
    ]
    limits = load_limits()
    assert limits.llm_per_episode == 20
    with StubLLMServer([scripted_responses()[3]] * 21) as stub:
        arbiter = LLMArbiter(LLMClient(LLMConfig(base_url=stub.base_url, model=uuid4().hex)))
        controller = Controller(agents, limits, arbiter.orchestrator_id)
        for step in range(1, 22):
            _ = play_step(arbiter, controller, step, obs, idle)
        assert len(stub.requests) == len(arbiter.llm_calls) == 20
        fallback = controller.events[-2]
        assert isinstance(fallback, Fallback) and "limit" in fallback.reason
        next_episode = Controller(agents, limits, arbiter.orchestrator_id)
        _ = play_step(arbiter, next_episode, 22, obs, idle)
        assert len(stub.requests) == len(arbiter.llm_calls) == 21
