"""Parse the unified diff GitHub returns in a file's `patch` field."""

import re
from dataclasses import dataclass

_HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@")


@dataclass(frozen=True)
class Line:
    number: int | None  # line number in the new file; None for a removed line
    marker: str  # "+", "-" or " "
    text: str
    at: int = 0  # this line's place in the new file: its number, or the line that follows it


def parse_patch(patch: str | None) -> list[Line]:
    """Return the diff lines in order, numbering those that exist in the new file."""
    lines: list[Line] = []
    number: int | None = None
    # split("\n"), not splitlines(): form feeds and U+2028 are not line breaks in a diff.
    for raw in (patch or "").split("\n"):
        if header := _HUNK.match(raw):
            # An empty new side ("+3,0") names the line before the gap, not the one after.
            number = int(header[1]) + (header[2] == "0")
        elif number is None or not raw or raw[0] not in "+- ":
            continue  # includes "\ No newline at end of file"
        elif raw[0] == "-":
            lines.append(Line(None, "-", raw[1:].removesuffix("\r"), at=number))
        else:
            lines.append(Line(number, raw[0], raw[1:].removesuffix("\r"), at=number))
            number += 1
    return lines


def right_side_lines(patch: str | None) -> dict[int, str]:
    """The lines GitHub accepts an inline comment on: added and context lines."""
    return {line.number: line.text for line in parse_patch(patch) if line.number is not None}
