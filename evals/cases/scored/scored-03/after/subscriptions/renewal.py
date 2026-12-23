"""Batch processor for due subscription renewals."""

from __future__ import annotations

from datetime import datetime
from typing import Protocol

from subscriptions.rules import Subscription, is_due_for_renewal, should_pause_trial


class Gateway(Protocol):
    def charge(self, subscription_id: str, amount_cents: int) -> None: ...


class Store(Protocol):
    def mark_canceled(self, subscription_id: str) -> None: ...
    def mark_paused(self, subscription_id: str) -> None: ...
    def mark_active(self, subscription_id: str) -> None: ...


def process_due_renewals(
    subscriptions: list[Subscription],
    now: datetime,
    gateway: Gateway,
    store: Store,
) -> dict[str, list[str]]:
    result: dict[str, list[str]] = {"renewed": [], "paused": [], "canceled": [], "failed": []}
    for sub in subscriptions:
        if not is_due_for_renewal(sub, now):
            continue
        try:
            if sub.status == "trial" and should_pause_trial(sub):
                store.mark_paused(sub.id)
                result["paused"].append(sub.id)
            elif sub.cancel_at_period_end and sub.status != "trial":
                store.mark_canceled(sub.id)
                result["canceled"].append(sub.id)
            else:
                gateway.charge(sub.id, sub.amount_cents)
                store.mark_active(sub.id)
                result["renewed"].append(sub.id)
        except RuntimeError:
            result["failed"].append(sub.id)
    return result
