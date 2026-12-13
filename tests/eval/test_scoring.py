"""Scoring on hand-made step counts: the table in `SCORING.md`, and the reference."""

import pytest

from grid_ensemble.eval.scoring import Outcome, final_score, raw_score, score, summarize


def test_completed_scenario_scores_eighty() -> None:
    assert raw_score(Outcome.COMPLETED, 2017, 2017) == 80.0


def test_game_over_scores_minus_one_hundred() -> None:
    assert raw_score(Outcome.GAME_OVER, 12, 2017) == -100.0


def test_timeout_scores_minus_one_hundred() -> None:
    assert raw_score(Outcome.TIMEOUT, 12, 2017) == -100.0


@pytest.mark.parametrize(
    ("steps", "expected"),
    [(0, -100.0), (100, -100.0 + 180.0 * 100 / 2000), (2000, 80.0)],
)
def test_truncated_interpolates_on_steps_survived(steps: int, expected: float) -> None:
    assert raw_score(Outcome.TRUNCATED, steps, 2000) == pytest.approx(expected)


def test_reference_makes_do_nothing_zero() -> None:
    reference = raw_score(Outcome.TRUNCATED, 204, 2017)
    assert score(reference, reference) == 0.0


def test_score_subtracts_the_reference() -> None:
    assert score(80.0, -81.0) == pytest.approx(161.0)


def test_timeout_keeps_its_fixed_score_without_a_reference() -> None:
    assert final_score(Outcome.TIMEOUT, 10, 2017, -81.0) == -100.0
    assert final_score(Outcome.COMPLETED, 2017, 2017, -100.0) == 180.0


def test_summarize_returns_mean_and_worst() -> None:
    mean, worst = summarize({"a": 10.0, "b": -5.0, "c": 0.0})
    assert mean == pytest.approx(5.0 / 3.0)
    assert worst == -5.0


def test_total_steps_must_be_positive() -> None:
    with pytest.raises(ValueError):
        raw_score(Outcome.TRUNCATED, 0, 0)
