"""Per-user quiet hours configuration for outbound messaging."""

from __future__ import annotations

from dataclasses import dataclass
from zoneinfo import ZoneInfo


@dataclass(frozen=True)
class QuietHours:
    start_hour: int
    end_hour: int
    timezone_name: str = "UTC"

    def __post_init__(self) -> None:
        if not (0 <= self.start_hour < 24 and 0 <= self.end_hour < 24):
            raise ValueError("hours must be in range 0..23")
        if self.timezone_name != "UTC":
            ZoneInfo(self.timezone_name)


def is_quiet_hour(window: QuietHours | None, hour: int) -> bool:
    """Return True if hour falls inside the user's quiet hours window."""
    if window is None:
        return False
    if not 0 <= hour < 24:
        raise ValueError("hour must be in range 0..23")
    if window.start_hour == window.end_hour:
        return False
    return window.start_hour <= hour < window.end_hour
