"""Slot filtering against maintenance windows."""

from scheduling.windows import TimeWindow, windows_overlap


def filter_available_slots(
    slots: list[TimeWindow],
    blocked: list[TimeWindow],
) -> list[TimeWindow]:
    """Return candidate slots that do not overlap any blocked window."""
    if not blocked:
        return list(slots)
    return [
        slot
        for slot in slots
        if not any(windows_overlap(slot, window) for window in blocked)
    ]
