"""Shared routing, deterministic arbitration and emergency-veto rules."""

from __future__ import annotations

from collections.abc import Sequence
from math import isfinite

from grid2op.Action import BaseAction

from grid_ensemble.agents.regime import RegimeObservation
from grid_ensemble.contract import Proposal
from grid_ensemble.contract.agent import action_digest
from grid_ensemble.control.context import Context
from grid_ensemble.control.errors import ControlError


def stress_regime(obs: RegimeObservation) -> str:
    """Use the workshop thresholds without changing the shipped agent labels."""
    rho = float(obs.rho.max())
    if not obs.line_status.all() or rho > 0.99:
        return "n-1"
    return "danger" if rho > 0.90 else "safe"


def collect_once(ctx: Context) -> list[Proposal[BaseAction]]:
    """Refuse repeated agent identities before any proposal is verified."""
    proposals = ctx.collect(ctx.step)
    ids = [proposal.agent_id for proposal in proposals]
    if not proposals or len(ids) != len(set(ids)):
        raise ControlError("expected a non-empty collection with at most one proposal per agent")
    return proposals


def ranked(proposals: Sequence[Proposal[BaseAction]]) -> list[Proposal[BaseAction]]:
    """Rank finite confidence first; stable sorting preserves agent order on ties."""
    def confidence(proposal: Proposal[BaseAction]) -> float:
        value = proposal.confidence
        return value if value is not None and isfinite(value) else float("-inf")

    return sorted(proposals, key=confidence, reverse=True)


def require_verification_capacity(ctx: Context, proposals: Sequence[Proposal[BaseAction]]) -> None:
    """Check capacity before starting a verification batch."""
    controller = ctx._controller
    remaining = controller.limits.simulate_per_step - controller.simulated
    if len(proposals) > remaining:
        raise ControlError(f"need {len(proposals)} verifications, only {remaining} remain")


def veto(ctx: Context, rejected: Sequence[Proposal[BaseAction]]) -> BaseAction:
    """Never disguise a rejected no-change action as an emergency fallback."""
    no_change = action_digest(ctx._controller.do_nothing)
    if any(action_digest(proposal.action) == no_change for proposal in rejected):
        raise ControlError(f"step {ctx.step}: no safe veto: verification rejected the no-change action")
    return ctx.fallback("veto", "all considered proposals were rejected; emergency no-change")
