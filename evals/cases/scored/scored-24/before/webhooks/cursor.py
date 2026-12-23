"""Cursor state tracking for outbound webhook delivery."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class DeliveryCursor:
    subscription_id: str
    last_delivered_id: int = 0

    def mark_delivered(self, event_id: int) -> None:
        if event_id > self.last_delivered_id:
            self.last_delivered_id = event_id
