import difflib
import random

import pytest

from reviewbot.diff import parse_patch, right_side_lines, shared_changes


def test_added_and_context_lines_get_right_side_numbers():
    patch = "@@ -1,3 +1,3 @@\n a\n-b\n+B\n c"
    assert right_side_lines(patch) == {1: "a", 2: "B", 3: "c"}


def test_several_hunks_restart_numbering_from_each_header():
    patch = "@@ -1 +1,2 @@\n a\n+b\n@@ -10,2 +11,2 @@ def f():\n x\n+y"
    assert right_side_lines(patch) == {1: "a", 2: "b", 11: "x", 12: "y"}


def test_no_newline_marker_is_not_a_line():
    patch = "@@ -1 +1 @@\n-a\n\\ No newline at end of file\n+b\n\\ No newline at end of file"
    assert right_side_lines(patch) == {1: "b"}


def test_new_file():
    assert right_side_lines("@@ -0,0 +1,2 @@\n+one\n+two") == {1: "one", 2: "two"}


def test_missing_or_empty_patch():
    assert right_side_lines(None) == {}
    assert right_side_lines("") == {}


def test_only_newlines_split_lines():
    # A form feed or U+2028 inside a source line must not shift later numbers.
    patch = "@@ -0,0 +1,2 @@\n+a\x0cb\u2028c\r\n+d"
    assert right_side_lines(patch) == {1: "a\x0cb\u2028c", 2: "d"}


def test_removed_lines_are_kept_without_a_number():
    lines = parse_patch("@@ -1,2 +1 @@\n-check_auth()\n run()")
    assert [(line.number, line.marker, line.text) for line in lines] == [
        (None, "-", "check_auth()"),
        (1, " ", "run()"),
    ]


def test_an_empty_new_side_places_removed_lines_after_the_named_line():
    assert parse_patch("@@ -3 +2,0 @@\n-x")[0].at == 3


WHOLE = "@@ -10,4 +10,6 @@\n a\n b\n+c\n+d\n e\n f"  # lines 10 to 15; 12 and 13 are added


def rows(patch):
    return [(line.at, line.marker, line.text) for line in parse_patch(patch)]


@pytest.mark.parametrize(
    ("newer", "expected"),
    [
        # Only line 13 is new; line 12 was there at the last review.
        (
            "@@ -11,3 +11,4 @@\n b\n c\n+d\n e",
            [(11, " ", "b"), (12, " ", "c"), (13, "+", "d"), (14, " ", "e")],
        ),
        # A line the pull request added earlier was removed again.
        ("@@ -12,3 +12,2 @@\n c\n-x\n d", [(12, " ", "c"), (13, "-", "x"), (13, " ", "d")]),
        # An earlier change was undone, so the whole diff shows line 14 as unchanged.
        ("@@ -14 +14 @@\n-x\n+e", [(14, "-", "x"), (14, "+", "e")]),
        # Removed just after the last line shown.
        ("@@ -15,2 +15 @@\n f\n-x", [(15, " ", "f"), (16, "-", "x")]),
        ("@@ -16 +15,0 @@\n-x", [(16, "-", "x")]),
        # Merged from the base branch, away from the pull request's changes.
        ("@@ -40,2 +40,3 @@\n g\n+h\n i", []),
        ("@@ -40,2 +40 @@\n g\n-h", []),
        # Part of a longer hunk: only the lines both diffs show are left.
        ("@@ -8,3 +8,5 @@\n+1\n+2\n a\n b\n+c", [(10, " ", "a"), (11, " ", "b"), (12, "+", "c")]),
        # A hunk left with unchanged lines only says nothing.
        ("@@ -14,4 +14,5 @@\n e\n f\n g\n+h\n i", []),
        ("", []),
    ],
)
def test_shared_changes(newer, expected):
    assert rows(shared_changes(newer, WHOLE)) == expected


def test_shared_changes_keeps_hunks_apart():
    whole = "@@ -1 +1,2 @@\n a\n+b\n@@ -20 +21,2 @@\n y\n+z"
    newer = "@@ -1 +1,2 @@\n a\n+b\n@@ -9 +10 @@\n-m\n+n\n@@ -20 +21,2 @@\n y\n+z"
    assert shared_changes(newer, whole).count("@@ -0,0 +") == 2
    assert right_side_lines(shared_changes(newer, whole)) == {1: "a", 2: "b", 21: "y", 22: "z"}


def test_a_repeated_line_matched_differently_is_not_lost():
    # The last push added a second "b"; the two diffs disagree about which one is new.
    whole = "@@ -1,3 +1,4 @@\n a\n+b\n b\n c"
    newer = "@@ -1,3 +1,4 @@\n a\n b\n+b\n c"
    assert added(shared_changes(newer, whole)) == {3}


def unified(old, new):
    return "\n".join(list(difflib.unified_diff(old, new, lineterm=""))[2:])


def added(patch):
    return {line.number for line in parse_patch(patch) if line.marker == "+"}


@pytest.mark.parametrize("seed", range(200))
def test_shared_changes_on_random_edits(seed):
    rng = random.Random(seed)

    def edit(lines):
        lines = list(lines)
        for _ in range(rng.randint(1, 4)):
            at = rng.randrange(len(lines) + 1)
            new = [f"n{rng.randrange(1000)}" for _ in range(rng.randint(0, 3))]
            lines[at : at + rng.randint(0, 3)] = new
        return lines

    base = [f"l{i}" for i in range(rng.randint(5, 60))]
    last = edit(base)
    head = edit(last)
    whole, newer = unified(base, head), unified(last, head)
    shared = shared_changes(newer, whole)
    # Every new line that GitHub accepts a comment on, numbered as in the new file.
    assert added(shared) == added(newer) & right_side_lines(whole).keys()
    assert right_side_lines(shared).items() <= right_side_lines(whole).items()
    assert right_side_lines(shared).items() <= right_side_lines(newer).items()
    assert all(head[n - 1] == text for n, text in right_side_lines(shared).items())
