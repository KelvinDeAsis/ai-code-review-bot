"""Check that the code a finding quotes really exists, without asking a model."""

import re
from collections.abc import Iterable

from reviewbot.context import view_rows

# The start of a row as the model sees it: line number and marker, or either alone. Only one space
# may come between them: after a wider gap, a "-" belongs to the code of an unchanged line.
_ROW_PREFIX = re.compile(r"\s*(?:\d+(?:\s[+|\-])?|[+|\-])(?:\s|$)")


def _flat(lines: Iterable[str]) -> str:
    """One string with every whitespace run, line breaks included, collapsed to a space."""
    return " ".join("\n".join(lines).split())


def haystacks(path: str, patch: str | None, content: str | None) -> list[str]:
    """Every run of consecutive lines a quote from this file may come from."""
    runs: list[list[tuple[str, str]]] = [[]]
    for row in view_rows(path, patch, content):
        if row is None:
            runs.append([])
        else:
            runs[-1].append((row.marker, row.text))
    # Each run as shown, then as the new file reads, then as the old one did.
    found = [
        _flat(text for marker, text in run if marker != left_out)
        for run in runs
        for left_out in (None, "-", "+")
    ]
    if content is not None:
        found.append(_flat(content.split("\n")))
    return found


def _quotes(evidence: str) -> list[str]:
    """The quote as written, and with the row prefixes copied along removed."""
    lines = evidence.split("\n")
    unprefixed = [
        line[match.end() :] if (match := _ROW_PREFIX.match(line)) else line for line in lines
    ]
    # Punctuation alone, such as "):", is found in almost any file.
    return [q for q in (_flat(lines), _flat(unprefixed)) if any(c.isalnum() for c in q)]


def is_quoted(evidence: str, hay: list[str]) -> bool:
    """Whether the quote is really there."""
    return any(quote in text for quote in _quotes(evidence) for text in hay)


def overlap(evidence: str, other: str) -> bool:
    """Whether one of two quotes contains the other."""
    return any(a in b or b in a for a in _quotes(evidence) for b in _quotes(other))
