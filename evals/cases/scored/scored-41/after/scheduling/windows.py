"""Half-open scheduling window definitions."""

from dataclasses import dataclass
from datetime import datetime, timezone


def _as_utc(value: datetime) -> datetime:
    if value.utcoffset() is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


@dataclass(frozen=True)
class TimeWindow:
    """A half-open time range. Naive timestamps are interpreted as UTC."""

    start: datetime
    end: datetime

    def __post_init__(self) -> None:
        if _as_utc(self.end) <= _as_utc(self.start):
            raise ValueError("window end must be after start")


def windows_overlap(first: TimeWindow, second: TimeWindow) -> bool:
    """Return True if two half-open [start, end) windows share any instant."""
    return _as_utc(first.start) < _as_utc(second.end) and _as_utc(second.start) < _as_utc(first.end)


def duration_minutes(window: TimeWindow) -> int:
    """Return the length of a time window in whole minutes."""
    elapsed = _as_utc(window.end) - _as_utc(window.start)
    return int(elapsed.total_seconds() // 60)
