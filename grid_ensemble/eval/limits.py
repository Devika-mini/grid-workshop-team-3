"""The limits of one scored run, read from `limits.toml` next to this file."""

import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Final

LIMITS_TOML: Final = Path(__file__).resolve().parent / "limits.toml"


class LimitsError(ValueError):
    """`limits.toml` holds a value this harness cannot read."""


@dataclass(frozen=True)
class Limits:
    """`max_steps` is `None` for every step of the scenario."""

    simulate_per_step: int = 8
    llm_per_episode: int = 20
    timeout_s: float = 600.0
    max_steps: int | None = None


def _integer(data: dict[str, object], key: str, default: int) -> int:
    value = data.get(key, default)
    if isinstance(value, bool) or not isinstance(value, int):
        raise LimitsError(f"{key} must be an integer, got {value!r}")
    return value


def _number(data: dict[str, object], key: str, default: float) -> float:
    value = data.get(key, default)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise LimitsError(f"{key} must be a number, got {value!r}")
    return float(value)


def load_limits(toml: Path = LIMITS_TOML) -> Limits:
    """Read the limits; a negative or zero limit is refused."""
    with toml.open("rb") as stream:
        data: dict[str, object] = tomllib.load(stream)
    raw_max_steps = data.get("max_steps", "all")
    if raw_max_steps is None or raw_max_steps == "all":
        max_steps = None
    elif isinstance(raw_max_steps, int) and not isinstance(raw_max_steps, bool) and raw_max_steps > 0:
        max_steps = raw_max_steps
    else:
        raise LimitsError(f"max_steps must be \"all\" or a positive integer, got {raw_max_steps!r}")
    limits = Limits(
        simulate_per_step=_integer(data, "simulate_per_step", 8),
        llm_per_episode=_integer(data, "llm_per_episode", 20),
        timeout_s=_number(data, "timeout_s", 600.0),
        max_steps=max_steps,
    )
    if limits.simulate_per_step <= 0 or limits.llm_per_episode <= 0 or limits.timeout_s <= 0:
        raise LimitsError(f"every limit must be positive, got {limits}")
    return limits
