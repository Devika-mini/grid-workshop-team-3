"""The facts one run returns: one record per scenario, and the paths of its artifacts."""

from dataclasses import dataclass
from pathlib import Path

from grid_ensemble.contract import TraceEvent
from grid_ensemble.eval.scoring import Outcome
from grid_ensemble.observability.models import ResultRow


@dataclass(frozen=True)
class ScenarioRun:
    """One scenario's facts, before and after the reference is subtracted."""

    scenario: str
    outcome: Outcome
    steps: int
    total_steps: int
    raw: float
    reference_raw: float
    final: float


@dataclass(frozen=True)
class RunArtifacts:
    """Where the run left its files and what it contained."""

    trace_path: Path
    result_path: Path
    scores_path: Path
    result: ResultRow
    events: tuple[TraceEvent, ...]
    scenarios: tuple[ScenarioRun, ...]
