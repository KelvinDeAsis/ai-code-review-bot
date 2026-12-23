"""Daily revenue rollup reporting."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone


@dataclass(frozen=True)
class RevenueEvent:
    occurred_at: datetime
    amount_cents: int
    refund: bool = False


def build_daily_revenue(
    events: list[RevenueEvent],
    start_date: date,
    end_date: date,
) -> dict[str, int]:
    if end_date < start_date:
        raise ValueError("end_date must not precede start_date")

    window_start = datetime.combine(start_date, time.min, tzinfo=timezone.utc)
    window_end = datetime.combine(end_date + timedelta(days=1), time.min, tzinfo=timezone.utc)

    totals: dict[str, int] = {}
    current = start_date
    while current <= end_date:
        totals[current.isoformat()] = 0
        current += timedelta(days=1)

    for event in events:
        ts = event.occurred_at.astimezone(timezone.utc)
        if ts < window_start or ts >= window_end:
            continue
        key = ts.date().isoformat()
        delta = -event.amount_cents if event.refund else event.amount_cents
        totals[key] += delta

    return totals
