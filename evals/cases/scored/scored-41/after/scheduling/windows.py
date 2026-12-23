"""Half-open scheduling window definitions."""

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class TimeWindow:
    start: datetime
    end: datetime

    def __post_init__(self) -> None:
        if self.end <= self.start:
            raise ValueError("window end must be after start")


def windows_overlap(first: TimeWindow, second: TimeWindow) -> bool:
    """Return True if two half-open [start, end) windows share any instant."""
    return first.start < second.end and second.start < first.end


def duration_minutes(window: TimeWindow) -> int:
    """Return the length of a time window in whole minutes."""
    return int((window.end - window.start).total_seconds() // 60)
