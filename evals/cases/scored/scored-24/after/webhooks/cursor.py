"""Cursor state tracking for outbound webhook delivery."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class DeliveryCursor:
    subscription_id: str
    last_delivered_id: int = 0
    last_seen_id: int = 0

    def mark_seen(self, event_id: int) -> None:
        if event_id > self.last_seen_id:
            self.last_seen_id = event_id

    def mark_delivered(self, event_id: int) -> None:
        if event_id > self.last_delivered_id:
            self.last_delivered_id = event_id

    def checkpoint_id(self) -> int:
        return self.last_seen_id
