"""Subscription renewal eligibility rules."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class Subscription:
    id: str
    status: str
    period_end: datetime
    amount_cents: int
    cancel_at_period_end: bool = False


def is_due_for_renewal(sub: Subscription, now: datetime) -> bool:
    return sub.status == "active" and sub.period_end <= now
