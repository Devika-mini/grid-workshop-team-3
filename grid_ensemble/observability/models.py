from collections.abc import Mapping, Sequence
from datetime import datetime, timedelta
from typing import Annotated, ClassVar, TypeAlias

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    RootModel,
    StringConstraints,
    ValidationError,
    field_validator,
)

from grid_ensemble.contract import TraceEvent, validate_trace

Digest = Annotated[str, StringConstraints(min_length=64, max_length=64, pattern=r"^[a-fA-F0-9]{64}$")]
JSONValue: TypeAlias = "str | int | float | bool | None | Sequence[JSONValue] | Mapping[str, JSONValue]"


class TraceRecord(RootModel[TraceEvent]):
    pass


class Submission(BaseModel):
    model_config: ClassVar[ConfigDict] = ConfigDict(strict=True, extra="forbid", frozen=True, allow_inf_nan=False)


class ResultRow(Submission):
    team: str
    rung: str
    strategy: str
    agent_ids: list[str]
    battery_id: str
    manifest_digest: Digest
    prediction_digest: Digest
    mean: float
    worst: float
    per_scenario: dict[str, float]
    created_at: AwareDatetime

    @field_validator("created_at")
    @classmethod
    def require_utc(cls, value: datetime) -> datetime:
        if value.utcoffset() != timedelta(0):
            raise ValueError("created_at must be UTC")
        return value


class Hint(Submission):
    team: str
    rung: str


class Announcement(Submission):
    text: str


class Snapshot(Submission):
    results: tuple[ResultRow, ...]
    hints: tuple[Hint, ...]
    announcements: tuple[Announcement, ...]

    def for_team(self, team: str | None) -> "Snapshot":
        """This snapshot narrowed to one team's rows and hints; `None` keeps every row."""
        if team is None:
            return self
        return Snapshot(
            results=tuple(row for row in self.results if row.team == team),
            hints=tuple(hint for hint in self.hints if hint.team == team),
            announcements=self.announcements,
        )


class InvalidTrace(ValueError):
    def __init__(self, violations: list[str]) -> None:
        super().__init__("Invalid trace")
        self.violations: list[str] = violations


def parse_trace(body: bytes) -> tuple[TraceEvent, ...]:
    """Keep the first copy of each event and preserve order within each step."""
    unique: dict[TraceEvent, None] = {}
    for number, line in enumerate(body.split(b"\n"), start=1):
        if not line.strip():
            continue
        try:
            event = TraceRecord.model_validate_json(line, strict=True).root
        except ValidationError as error:
            raise InvalidTrace([f"line {number}: {error.error_count()} event validation error(s)"]) from error
        unique[event] = None
    events = tuple(sorted(unique, key=lambda event: event.step))
    violations = validate_trace(events)
    if violations:
        raise InvalidTrace(violations)
    return events
