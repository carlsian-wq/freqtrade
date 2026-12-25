"""Pure risk-envelope math for the desk. No I/O.

Envelope (2026-12-12): max 5x leverage per position (further capped at the
pair's exchange maximum by the orchestrator before evaluation), max 10% of
equity as total margin, max 4 open positions, max 2.5% of equity risk per
trade. Margin is split evenly across the position slots, then shrunk by the
per-trade risk budget and any requested size.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

SIDES = ("long", "short")


@dataclass(frozen=True)
class RiskEnvelope:
    max_leverage: float = 5.0
    max_equity_fraction: float = 0.10
    max_positions: int = 4
    # Correlated alt setups behave as one bet; half the book per direction.
    max_positions_per_side: int = 2
    max_risk_per_trade: float = 0.025
    # Portfolio risk in residual initial-R units (1R per fresh position,
    # 0.5R after a half scale-out) so a moved stop does not shrink open risk.
    max_open_r: float = 8.0
    max_correlated_r: float = 4.0
    # Keep the stop this fraction inside the naive liquidation distance.
    liquidation_buffer: float = 0.20


@dataclass(frozen=True)
class OrderPlan:
    pair: str
    side: str
    equity: float
    open_positions: int
    open_margin: float
    leverage: float
    stop_distance: float
    requested_margin: float | None = None
    open_long: int = 0
    open_short: int = 0
    open_r: float = 0.0
    side_r: float = 0.0
    daily_locked: bool = False


@dataclass(frozen=True)
class RiskDecision:
    approved: bool
    leverage: float
    margin: float
    risk_amount: float
    violations: tuple[str, ...]

    def as_dict(self) -> dict:
        return asdict(self)


def evaluate(plan: OrderPlan, envelope: RiskEnvelope = RiskEnvelope()) -> RiskDecision:
    """Size an order inside the envelope, or reject it with reasons."""
    violations: list[str] = []

    if plan.side not in SIDES:
        violations.append(f"side must be one of {SIDES}")
    if plan.equity <= 0:
        violations.append("equity must be positive")
    if not 0 < plan.stop_distance < 1:
        violations.append("stop_distance must be between 0 and 1")
    if plan.leverage <= 0:
        violations.append("leverage must be positive")
    if plan.open_positions < 0 or plan.open_margin < 0 or plan.open_long < 0 or plan.open_short < 0:
        violations.append("account state cannot be negative")
    if envelope.max_positions <= 0:
        violations.append("max_positions must be positive")

    leverage = min(plan.leverage, envelope.max_leverage)

    if plan.open_positions >= envelope.max_positions:
        violations.append(f"position cap reached ({plan.open_positions}/{envelope.max_positions})")

    per_side = plan.open_long if plan.side == "long" else plan.open_short
    if envelope.max_positions_per_side > 0 and per_side >= envelope.max_positions_per_side:
        violations.append(
            f"{plan.side} position cap reached ({per_side}/{envelope.max_positions_per_side})"
        )

    if plan.daily_locked:
        violations.append("daily loss lock active (resets at 00:00 UTC or resume)")

    if envelope.max_open_r > 0 and plan.open_r + 1.0 > envelope.max_open_r:
        violations.append(
            f"open R budget exhausted ({plan.open_r:.1f}+1 > {envelope.max_open_r:g})"
        )
    if envelope.max_correlated_r > 0 and plan.side_r + 1.0 > envelope.max_correlated_r:
        violations.append(
            f"{plan.side} correlated R exhausted ({plan.side_r:.1f}+1 > {envelope.max_correlated_r:g})"
        )

    total_margin_cap = envelope.max_equity_fraction * plan.equity
    remaining_margin = total_margin_cap - plan.open_margin
    if remaining_margin <= 0:
        violations.append("margin budget exhausted")

    per_position_cap = total_margin_cap / envelope.max_positions if envelope.max_positions else 0.0
    risk_budget = envelope.max_risk_per_trade * plan.equity
    margin_by_risk = (
        risk_budget / (leverage * plan.stop_distance)
        if leverage > 0 and plan.stop_distance > 0
        else 0.0
    )
    margin = min(per_position_cap, max(remaining_margin, 0.0), margin_by_risk)

    if plan.requested_margin is not None:
        if plan.requested_margin <= 0:
            violations.append("requested margin must be positive")
        else:
            margin = min(margin, plan.requested_margin)

    if leverage > 1 and plan.stop_distance >= (1.0 / leverage) * (1.0 - envelope.liquidation_buffer):
        violations.append(
            f"stop {plan.stop_distance:.4f} too close to liquidation at {leverage:g}x"
        )

    if margin <= 0:
        violations.append("computed margin is zero")

    risk_amount = margin * leverage * plan.stop_distance
    return RiskDecision(
        approved=not violations,
        leverage=leverage,
        margin=round(margin, 8),
        risk_amount=round(risk_amount, 8),
        violations=tuple(violations),
    )
