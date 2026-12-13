"""Every shipped schema accepts an instance of its model and rejects a malformed one."""

import json
from pathlib import Path

import jsonschema
import pytest

from grid_ensemble.contract import (
    Commit,
    Fallback,
    LLMCall,
    Propose,
    Route,
    Verify,
)
from grid_ensemble.contract.export_schema import SCHEMA_DIR, export_schemas

INSTANCES: dict[str, object] = {
    "route": Route(step=1, kind="route", regime="stressed", rho_max=0.9, gate="wide").model_dump(),
    "propose": Propose(step=1, kind="propose", agent_id="greedy", confidence=0.5, rationale=None,
                       proposal_id="p1", action_digest="sha256:aaa").model_dump(),
    "verify": Verify(step=1, kind="verify", agent_id="greedy", sim_rho_max=0.8, sim_done=False,
                     sim_exception_count=0, verdict="PASS", proposal_id="p1",
                     action_digest="sha256:aaa").model_dump(),
    "fallback": Fallback(step=1, kind="fallback", from_agent="greedy", to_agent="do_nothing",
                         reason="rho").model_dump(),
    "commit": Commit(step=1, kind="commit", agent_id="do_nothing", arbitrator="rule",
                     proposal_id="p1", action_digest="sha256:bbb").model_dump(),
    "llm_call": LLMCall(step=1, kind="llm_call", prompt_digest="sha256:ccc", latency_ms=120, tokens=80,
                        choice="do_nothing", valid=True).model_dump(),
    "trace_event": {"step": 1, "kind": "route", "regime": "stressed", "rho_max": 0.9, "gate": "wide"},
}

BAD_INSTANCES: dict[str, object] = {
    "route": {"step": 1, "kind": "route", "regime": "stressed"},
    "propose": {"step": 1, "kind": "proposal", "agent_id": "greedy", "confidence": 0.5,
                "rationale": None, "action_digest": "sha256:aaa"},
    "verify": {"step": 1, "kind": "verify", "agent_id": "greedy", "sim_rho_max": 0.8, "sim_done": False,
               "sim_exception_count": 0, "verdict": "MAYBE"},
    "fallback": {"step": 1, "kind": "fallback", "from_agent": "greedy", "to_agent": "do_nothing"},
    "commit": {"step": 1, "kind": "commit", "agent_id": "do_nothing", "arbitrator": "rule"},
    "llm_call": {"step": 1, "kind": "llm_call", "prompt_digest": "sha256:ccc", "latency_ms": "slow",
                 "tokens": 80, "choice": "do_nothing", "valid": True},
    "trace_event": {"step": 1, "kind": "no_such_event"},
}


def _load(name: str) -> dict[str, object]:
    return json.loads((SCHEMA_DIR / f"{name}.schema.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("name", sorted(INSTANCES))
def test_schema_accepts_instance_when_valid(name: str) -> None:
    jsonschema.validate(INSTANCES[name], _load(name))


@pytest.mark.parametrize("name", sorted(BAD_INSTANCES))
def test_schema_rejects_instance_when_malformed(name: str) -> None:
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(BAD_INSTANCES[name], _load(name))


def test_shipped_schemas_match_models_when_regenerated(tmp_path: Path) -> None:
    for written in export_schemas(tmp_path):
        assert written.read_text(encoding="utf-8") == (SCHEMA_DIR / written.name).read_text(
            encoding="utf-8"
        )
