"""Batched outbound webhook event dispatcher."""

from __future__ import annotations

from typing import Callable, Protocol

from webhooks.cursor import DeliveryCursor


class EventStore(Protocol):
    def fetch_after(self, subscription_id: str, cursor_id: int, limit: int) -> list[dict]: ...
    def load_cursor(self, subscription_id: str) -> int: ...
    def save_cursor(self, subscription_id: str, cursor_id: int) -> None: ...


def dispatch_pending_events(
    store: EventStore,
    subscription_id: str,
    send_batch: Callable[[list[dict]], None],
    *,
    batch_size: int = 50,
    max_batches: int = 10,
) -> int:
    """Deliver pending webhook events in batches and persist cursor progress."""
    initial_id = store.load_cursor(subscription_id)
    cursor = DeliveryCursor(
        subscription_id=subscription_id,
        last_delivered_id=initial_id,
        last_seen_id=initial_id,
    )
    delivered_count = 0
    try:
        for _ in range(max_batches):
            batch = store.fetch_after(subscription_id, cursor.last_delivered_id, batch_size)
            if not batch:
                break
            for event in batch:
                cursor.mark_seen(event["id"])
            try:
                send_batch(batch)
            except RuntimeError:
                break
            for event in batch:
                cursor.mark_delivered(event["id"])
            delivered_count += len(batch)
    finally:
        store.save_cursor(subscription_id, cursor.checkpoint_id())
    return delivered_count
