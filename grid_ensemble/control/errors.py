"""Controller errors: a broken trace, an exceeded simulate budget, a step without a commit."""

from typing import final


@final
class TraceViolation(RuntimeError):
    """The events of a step break `validate_trace`, or a call came after the commit."""

    def __init__(self, violations: list[str]) -> None:
        super().__init__("; ".join(violations))
        self.violations: list[str] = violations


@final
class SimulateBudgetExceeded(RuntimeError):
    """`verify` was called more times in one step than the simulate budget allows."""

    def __init__(self, budget: int) -> None:
        super().__init__(f"simulate budget of {budget} calls per step exceeded")
        self.budget: int = budget


@final
class ControlError(RuntimeError):
    """The orchestrator stepped outside the contract (for example: no proposal to verify)."""
