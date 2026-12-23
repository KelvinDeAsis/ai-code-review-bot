"""Notification dispatch filtering for messaging reminders."""

from __future__ import annotations

from dataclasses import dataclass

from messaging.quiet_hours import QuietHours, is_quiet_hour


@dataclass(frozen=True)
class RecipientPrefs:
    user_id: str
    quiet_hours: QuietHours | None = None


def filter_deliverable(
    recipients: list[RecipientPrefs],
    local_hour_by_user: dict[str, int],
) -> list[str]:
    """Return user IDs eligible to receive notifications right now."""
    deliverable: list[str] = []
    for recipient in recipients:
        hour = local_hour_by_user.get(recipient.user_id)
        if hour is None:
            continue
        if is_quiet_hour(recipient.quiet_hours, hour):
            continue
        deliverable.append(recipient.user_id)
    return deliverable
