"""Notification dispatch filtering for messaging reminders."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from messaging.quiet_hours import QuietHours, is_quiet_hour


@dataclass(frozen=True)
class RecipientPrefs:
    user_id: str
    quiet_hours: QuietHours | None = None


def _local_hour(now_utc: datetime, tz_name: str) -> int:
    if now_utc.tzinfo is None or now_utc.utcoffset() is None:
        now_utc = now_utc.replace(tzinfo=timezone.utc)
    local_zone = timezone.utc if tz_name == "UTC" else ZoneInfo(tz_name)
    return now_utc.astimezone(local_zone).hour


def filter_deliverable(
    recipients: list[RecipientPrefs],
    now_utc: datetime,
) -> list[str]:
    """Return user IDs eligible to receive notifications at now_utc."""
    deliverable: list[str] = []
    for recipient in recipients:
        if recipient.quiet_hours is None:
            deliverable.append(recipient.user_id)
            continue
        hour = _local_hour(now_utc, recipient.quiet_hours.timezone_name)
        if is_quiet_hour(recipient.quiet_hours, hour):
            continue
        deliverable.append(recipient.user_id)
    return deliverable
