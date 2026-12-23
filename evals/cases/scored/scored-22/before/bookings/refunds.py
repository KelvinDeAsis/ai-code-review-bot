"""Cancellation refund calculation helpers for bookings."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP

DEFAULT_TIERS: tuple[tuple[int, int], ...] = (
    (72, 100),
    (24, 50),
    (0, 0),
)


def calculate_refund_cents(
    total_cents: int,
    start_at: datetime,
    cancelled_at: datetime,
    *,
    tiers: tuple[tuple[int, int], ...] = DEFAULT_TIERS,
) -> int:
    """Calculate the refund amount in cents based on cancellation timing."""
    if total_cents < 0:
        raise ValueError("total_cents must be non-negative")
    if any(not 0 <= pct <= 100 for _, pct in tiers):
        raise ValueError("tier percentages must be in range 0..100")
    hours_before = (start_at - cancelled_at).total_seconds() / 3600
    refund_pct = 0
    for min_hours, pct in sorted(tiers, reverse=True):
        if hours_before >= min_hours:
            refund_pct = pct
            break
    raw = Decimal(total_cents) * Decimal(refund_pct) / Decimal(100)
    return int(raw.quantize(Decimal("1"), rounding=ROUND_HALF_UP))
