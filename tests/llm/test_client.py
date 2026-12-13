import json
import selectors
import subprocess
import sys
from pathlib import Path
from uuid import uuid4

import pytest

from grid_ensemble.llm.client import LLMClient, LLMError, LLMMalformed, LLMTimeout
from grid_ensemble.llm.config import LLMConfig
from grid_ensemble.llm.stub import StubLLMServer, StubResponse, scripted_responses


@pytest.mark.parametrize("index, tokens", [(0, 17), (1, None)])
def test_decide_accepts_plain_and_fenced_json(index: int, tokens: int | None) -> None:
    with StubLLMServer([scripted_responses()[index]]) as stub:
        decision = LLMClient(LLMConfig(base_url=stub.base_url, model=uuid4().hex)).decide(
            "Test prompt", ["first", "second"],
        )
    assert (decision.choice, decision.reason, decision.tokens) == ("first", "stub choice", tokens)


@pytest.mark.parametrize(
    "index, error", [(2, LLMMalformed), (3, LLMMalformed), (4, LLMTimeout), (5, LLMError)],
)
def test_decide_classifies_scripted_failure(index: int, error: type[LLMError]) -> None:
    with StubLLMServer([scripted_responses()[index]]) as stub:
        client = LLMClient(LLMConfig(base_url=stub.base_url, model=uuid4().hex, timeout_s=0.15))
        with pytest.raises(error) as raised:
            client.decide("Test prompt", ["first", "second"])
        assert type(raised.value) is error


@pytest.mark.parametrize("content", ['{"choice":"first"}', '{"choice":"first","reason":5}', '[]'])
def test_decide_requires_choice_and_text_reason(content: str) -> None:
    response = StubResponse.completion(content, tokens=12)
    with StubLLMServer([response]) as stub:
        client = LLMClient(LLMConfig(base_url=stub.base_url, model=uuid4().hex))
        with pytest.raises(LLMMalformed) as raised:
            client.decide("Test prompt", ["first"])
        assert raised.value.tokens == 12


@pytest.mark.parametrize("with_key", [True, False])
def test_request_reads_named_environment_variable_only_in_header(
    monkeypatch: pytest.MonkeyPatch, with_key: bool,
) -> None:
    env_name, secret, model = f"TEST_{uuid4().hex}", uuid4().hex, uuid4().hex
    with StubLLMServer() as stub:
        client = LLMClient(LLMConfig(base_url=stub.base_url + "/", model=model, auth_env=env_name))
        if with_key:
            monkeypatch.setenv(env_name, secret)
        client.decide("Test prompt", ["first"])
        request, = stub.requests
    assert request.path == "/chat/completions"
    assert request.authorization == (f"Bearer {secret}" if with_key else None)
    assert secret.encode() not in request.body
    payload = json.loads(request.body)
    assert set(payload) == {"model", "temperature", "messages"}
    assert payload["model"] == model
    assert payload["temperature"] == 0
    assert [entry["role"] for entry in payload["messages"]] == ["system", "user"]


def test_config_loads_toml_from_environment_or_explicit_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    with StubLLMServer() as stub:
        path = tmp_path / "local.toml"
        model = uuid4().hex
        path.write_text(f'base_url = "{stub.base_url}"\nmodel = "{model}"\nauth_env = "TEST_LLM_KEY"\n')
        monkeypatch.setenv("GRID_ENSEMBLE_LLM_CONFIG", str(path))
        config = LLMConfig.load()
        monkeypatch.setenv("GRID_ENSEMBLE_LLM_CONFIG", str(tmp_path / "absent"))
        assert config == LLMConfig.load(path)
    assert (config.base_url, config.model, config.auth_env, config.timeout_s) == (
        stub.base_url, model, "TEST_LLM_KEY", 5.0,
    )


def test_cli_prints_bound_port_and_serves_the_script() -> None:
    with subprocess.Popen(
        [sys.executable, "-m", "grid_ensemble.llm.stub", "--port", "0"],
        stdout=subprocess.PIPE,
    ) as process:
        try:
            assert process.stdout is not None
            with selectors.DefaultSelector() as selector:
                selector.register(process.stdout, selectors.EVENT_READ)
                assert selector.select(timeout=10), "stub did not announce a port"
            port = int(process.stdout.readline())
            client = LLMClient(LLMConfig(base_url=f"http://127.0.0.1:{port}", model=uuid4().hex))
            assert client.decide("Test prompt", ["first"]).choice == "first"
        finally:
            process.terminate()
