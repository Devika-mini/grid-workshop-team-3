"""The score of one scenario and of a battery. The formula is in `SCORING.md`."""

from dataclasses import dataclass
from enum import Enum
from statistics import fmean
from typing import Final


class Outcome(str, Enum):
    """How a scenario ended for the orchestrator under test."""

    COMPLETED = "completed"
    GAME_OVER = "game_over"
    TRUNCATED = "truncated"
    TIMEOUT = "timeout"


COMPLETED_SCORE: Final = 80.0
GAME_OVER_SCORE: Final = -100.0
TIMEOUT_SCORE: Final = -100.0


@dataclass(frozen=True)
class ScenarioOutcome:
    """`steps` is the number of `env.step` calls made; `total_steps` the length of the scenario."""

    scenario: str
    outcome: Outcome
    steps: int
    total_steps: int

    def raw_score(self) -> float:
        """The raw score, before the do-nothing reference is subtracted."""
        return raw_score(self.outcome, self.steps, self.total_steps)


def raw_score(outcome: Outcome, steps: int, total_steps: int) -> float:
    """Completed 80, game over or timeout -100, otherwise -100 + 180 * steps / total_steps."""
    if total_steps <= 0:
        raise ValueError(f"total_steps must be positive, got {total_steps}")
    if steps < 0 or steps > total_steps:
        raise ValueError(f"steps {steps} outside 0..{total_steps}")
    match outcome:
        case Outcome.COMPLETED:
            return COMPLETED_SCORE
        case Outcome.GAME_OVER | Outcome.TIMEOUT:
            return GAME_OVER_SCORE
        case Outcome.TRUNCATED:
            return GAME_OVER_SCORE + (COMPLETED_SCORE - GAME_OVER_SCORE) * steps / total_steps


def score(raw: float, reference_raw: float) -> float:
    """The raw score with the do-nothing agent's raw score on the same scenario subtracted."""
    return raw - reference_raw


def final_score(outcome: Outcome, steps: int, total_steps: int, reference_raw: float) -> float:
    """The scored value; a timeout is -100 outright, every other outcome is relative."""
    if outcome is Outcome.TIMEOUT:
        return TIMEOUT_SCORE
    return score(raw_score(outcome, steps, total_steps), reference_raw)


def summarize(scores: dict[str, float]) -> tuple[float, float]:
    """The mean and the worst score over the scenarios."""
    if not scores:
        raise ValueError("no scenario to summarize")
    return fmean(scores.values()), min(scores.values())
