"""Cancellation refund calculation helpers for bookings."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP

DEFAULT_TIERS: tuple[tuple[int, int], ...] = (
    (72, 100),
    (24, 50),
    (0, 0),
)


def _require_aware(value: datetime, name: str) -> None:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(f"{name} must be timezone-aware")


def calculate_refund_cents(
    total_cents: int,
    start_at: datetime,
    cancelled_at: datetime,
    *,
    tiers: tuple[tuple[int, int], ...] = DEFAULT_TIERS,
    deductions_cents: list[int] | None = None,
) -> int:
    """Calculate the refund amount in cents based on cancellation timing."""
    if total_cents < 0:
        raise ValueError("total_cents must be non-negative")
    _require_aware(start_at, "start_at")
    _require_aware(cancelled_at, "cancelled_at")
    applied_deductions = [] if deductions_cents is None else deductions_cents
    if any(amount < 0 for amount in applied_deductions):
        raise ValueError("deductions must be non-negative")
    if any(not 0 <= pct <= 100 for _, pct in tiers):
        raise ValueError("tier percentages must be in range 0..100")
    elapsed = start_at.astimezone(timezone.utc) - cancelled_at.astimezone(timezone.utc)
    hours_before = elapsed.total_seconds() / 3600
    refund_pct = 0
    for min_hours, pct in sorted(tiers, reverse=True):
        if hours_before >= min_hours:
            refund_pct = pct
            break
    gross = (Decimal(total_cents) * Decimal(refund_pct) / Decimal(100)).quantize(
        Decimal("1"), rounding=ROUND_HALF_UP
    )
    net = int(gross) - sum(applied_deductions)
    return max(0, net)


def summarize_refund(
    total_cents: int,
    start_at: datetime,
    cancelled_at: datetime,
    *,
    deductions_cents: list[int] | None = None,
) -> dict[str, int]:
    """Return gross total, refunded cents, and retained fee cents."""
    refund_cents = calculate_refund_cents(
        total_cents,
        start_at,
        cancelled_at,
        deductions_cents=deductions_cents,
    )
    return {
        "total_cents": total_cents,
        "refund_cents": refund_cents,
        "retained_cents": total_cents - refund_cents,
    }
