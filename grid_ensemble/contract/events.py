"""Trace events: one record per thing the controller did at a step."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field


class _Event(BaseModel):
    """Base for every trace event; each subclass tags itself with a `kind` literal."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    step: int
    scenario: str | None = None


class Route(_Event):
    """The controller measured grid stress and chose a gate."""

    kind: Literal["route"]
    regime: str
    rho_max: float
    gate: str


class Propose(_Event):
    """An agent offered an action; only its identity and digest are recorded."""

    kind: Literal["propose"]
    agent_id: str
    confidence: float | None
    rationale: str | None
    proposal_id: str
    action_digest: str


class Verify(_Event):
    """The simulator checked one proposal."""

    kind: Literal["verify"]
    agent_id: str
    sim_rho_max: float | None
    sim_done: bool
    sim_exception_count: int
    verdict: Literal["PASS", "REJECT"]
    proposal_id: str
    action_digest: str


class Fallback(_Event):
    """The controller switched from one agent to another instead of using a proposal."""

    kind: Literal["fallback"]
    from_agent: str | None
    to_agent: str | None
    reason: str
    emergency: bool = False
    action_digest: str | None = None


class Commit(_Event):
    """The controller sent one action to the grid; the last event of its step."""

    kind: Literal["commit"]
    agent_id: str | None
    arbitrator: str
    proposal_id: str
    action_digest: str


class LLMCall(_Event):
    """The controller asked an LLM arbiter for a choice."""

    kind: Literal["llm_call"]
    prompt_digest: str
    latency_ms: int
    tokens: int | None
    choice: str
    valid: bool


EVENT_MODELS: tuple[tuple[str, type[_Event]], ...] = (
    ("route", Route),
    ("propose", Propose),
    ("verify", Verify),
    ("fallback", Fallback),
    ("commit", Commit),
    ("llm_call", LLMCall),
)

TraceEvent = Annotated[
    Route | Propose | Verify | Fallback | Commit | LLMCall,
    Field(discriminator="kind"),
]
