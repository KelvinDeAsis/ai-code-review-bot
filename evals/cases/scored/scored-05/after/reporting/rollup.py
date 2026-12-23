"""Daily revenue rollup reporting."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo


@dataclass(frozen=True)
class RevenueEvent:
    occurred_at: datetime
    amount_cents: int
    refund: bool = False


def _ensure_aware_utc(ts: datetime) -> datetime:
    if ts.tzinfo is None:
        return ts.replace(tzinfo=timezone.utc)
    return ts.astimezone(timezone.utc)


def build_daily_revenue(
    events: list[RevenueEvent],
    start_date: date,
    end_date: date,
    tz_name: str = "UTC",
) -> dict[str, int]:
    if end_date < start_date:
        raise ValueError("end_date must not precede start_date")

    tz = timezone.utc if tz_name == "UTC" else ZoneInfo(tz_name)
    end_exclusive = end_date + timedelta(days=1)
    window_start = datetime.combine(start_date, time.min, tzinfo=tz)
    window_end = datetime.combine(end_exclusive, time.min, tzinfo=timezone.utc)

    totals: dict[str, int] = {}
    current = start_date
    while current <= end_date:
        totals[current.isoformat()] = 0
        current += timedelta(days=1)

    for event in events:
        local_ts = _ensure_aware_utc(event.occurred_at).astimezone(tz)
        if local_ts < window_start or local_ts >= window_end:
            continue
        key = local_ts.date().isoformat()
        if key not in totals:
            continue
        delta = -event.amount_cents if event.refund else event.amount_cents
        totals[key] += delta

    return totals


def summarize_range(
    events: list[RevenueEvent],
    start_date: date,
    end_date: date,
    tz_name: str = "UTC",
) -> dict[str, object]:
    daily = build_daily_revenue(events, start_date, end_date, tz_name=tz_name)
    total_cents = sum(daily.values())
    active_days = sum(1 for amount in daily.values() if amount != 0)
    return {
        "timezone": tz_name,
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "total_cents": total_cents,
        "active_days": active_days,
        "daily": daily,
    }
