import time

import pytest

from reviewbot.evidence import haystacks, is_quoted

CONTENT = """def load(name):
    query = build(name)
    rows = run(query)
    return rows

LIMIT = 10
"""
PATCH = """@@ -1,4 +1,3 @@
 def load(name):
-    check_auth(name)
-    log(name)
+    query = build(name)
     rows = run(query)"""


def supported(evidence: str, patch: str = PATCH, content: str | None = CONTENT) -> bool:
    return is_quoted(evidence, haystacks("a.py", patch, content))


@pytest.mark.parametrize(
    "evidence",
    [
        "    query = build(name)",
        "query   =\tbuild(name)",
        "rows = run",
        "     2 +     query = build(name)",
        "2 +     query = build(name)",
        "       |     return rows",
        "     3       rows = run(query)",
        "       -     check_auth(name)",
        "- check_auth(name)",
        "query = build(name)\nrows = run(query)",
        "     2 +     query = build(name)\n     3       rows = run(query)",
        "def load(name):\n\n    query = build(name)",
        "check_auth(name)\nlog(name)",  # consecutive in the old file
        "log(name)\nrows = run(query)",
        "-    log(name)\n+    query = build(name)",  # consecutive as shown
        "def load(name):\n    check_auth(name)",
        "LIMIT = 10",  # in the file, outside what was shown
    ],
)
def test_evidence_that_is_there(evidence):
    assert supported(evidence)


@pytest.mark.parametrize(
    "evidence",
    [
        "delete(name)",
        "query = build(name)\nreturn rows",  # not consecutive
        "check_auth(name)\nrows = run(query)",
        "",
        "   \n  ",
        "):",
        "- )",
        "3 +",
    ],
)
def test_evidence_that_is_not_there(evidence):
    assert not supported(evidence)


def test_a_code_line_that_starts_like_a_prefix_is_matched_as_written():
    patch = "@@ -1 +1,2 @@\n total = (a\n+    - b)"
    assert supported("- b)", patch, None)


def test_a_copied_row_keeps_a_sign_that_belongs_to_the_code():
    patch = "@@ -1,2 +1,3 @@\n total = (a\n     - b)\n+done()"
    rows = "     1   total = (a\n     2       - b)\n     3 + done()"
    assert supported(rows, patch, None)


def test_without_content_only_the_shown_lines_count():
    assert supported("check_auth(name)", content=None)
    assert not supported("LIMIT = 10", content=None)


def test_lines_across_a_gap_are_not_consecutive():
    patch = "@@ -1 +1 @@\n+first()\n@@ -9 +9 @@\n+ninth()"
    assert supported("ninth()", patch, None)
    assert not supported("first()\nninth()", patch, None)


@pytest.mark.parametrize(
    "evidence",
    [" " * 200_000 + "!", "1" * 200_000 + "!", "1 " * 100_000, "a" * 50_000 + "b"],
)
def test_hostile_evidence_is_handled_quickly(evidence):
    hay = haystacks("a.py", "@@ -0,0 +1 @@\n+" + "a" * 500_000, None)
    started = time.perf_counter()
    for _ in range(5):
        is_quoted(evidence, hay)
    assert time.perf_counter() - started < 2
