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


def shared_changes(newer: str, whole: str) -> str:
    """The changes in `newer` on lines that `whole` shows, as a patch. Both end at the same commit.

    A merge from the base branch puts changes in `newer` that the pull request did not make.
    A new line that `whole` shows as unchanged still counts: Git can match repeated lines
    differently in the two diffs, and skipping it would leave it unreviewed.
    """
    shown = right_side_lines(whole)
    hunks: list[list[Line]] = []
    expected = None
    for line in parse_patch(newer):
        if line.number is None:
            # Removed since: no line of `whole` to match, so keep it when it sat beside one.
            if line.at not in shown and line.at - 1 not in shown:
                continue
        elif line.number not in shown:
            continue
        if line.at != expected:
            hunks.append([])
        hunks[-1].append(line)
        expected = line.at + (line.number is not None)

    rows = []
    for hunk in hunks:
        if all(line.marker == " " for line in hunk):
            continue
        size = sum(line.number is not None for line in hunk)
        rows.append(f"@@ -0,0 +{hunk[0].at - (size == 0)},{size} @@")  # the old side is not used
        rows += [line.marker + line.text for line in hunk]
    return "\n".join(rows)
