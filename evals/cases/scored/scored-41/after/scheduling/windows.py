"""Half-open scheduling window definitions."""

from dataclasses import dataclass
from datetime import datetime, timedelta


def _elapsed_since_utc_epoch(value: datetime) -> timedelta:
    wall_time = value.replace(tzinfo=None) - datetime(1970, 1, 1)
    return wall_time - (value.utcoffset() or timedelta())


@dataclass(frozen=True)
class TimeWindow:
    """A half-open time range. Naive timestamps are interpreted as UTC."""

    start: datetime
    end: datetime

    def __post_init__(self) -> None:
        if _elapsed_since_utc_epoch(self.end) <= _elapsed_since_utc_epoch(self.start):
            raise ValueError("window end must be after start")


def windows_overlap(first: TimeWindow, second: TimeWindow) -> bool:
    """Return True if two half-open [start, end) windows share any instant."""
    return (
        _elapsed_since_utc_epoch(first.start) < _elapsed_since_utc_epoch(second.end)
        and _elapsed_since_utc_epoch(second.start) < _elapsed_since_utc_epoch(first.end)
    )


def duration_minutes(window: TimeWindow) -> int:
    """Return the length of a time window in whole minutes."""
    elapsed = _elapsed_since_utc_epoch(window.end) - _elapsed_since_utc_epoch(window.start)
    return elapsed // timedelta(minutes=1)
