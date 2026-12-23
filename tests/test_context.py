import difflib
import re
import subprocess
import sys

import pytest

from reviewbot.context import render_file
from reviewbot.diff import right_side_lines


def patch_for(before: str, after: str, context: int = 0) -> str:
    """A GitHub-style patch: hunks only, with little context so function lines must be added."""
    lines = difflib.unified_diff(before.split("\n"), after.split("\n"), lineterm="", n=context)
    return "\n".join(list(lines)[2:])


def rows(path: str, before: str, after: str, context: int = 0) -> list[str]:
    return render_file(path, patch_for(before, after, context), after)


def extra(path: str, before: str, after: str) -> list[str]:
    """The unnumbered function lines added around the diff."""
    return [row[9:] for row in rows(path, before, after) if row.startswith("       | ")]


def changed(path: str, after: str, target: str) -> list[str]:
    """Context shown when the line holding `target` is the only change."""
    return extra(path, after.replace(target, "OLD"), after)


PYTHON = """import os


class Repo:
    size = 1

    @cached
    @logged("x")
    def load(self, name):
        def inner(value):
            return value + 1

        path = name
        return inner(path)

    async def save(self):
        await self.flush()
"""


def test_python_method_includes_decorators_and_not_the_class():
    shown = changed("a.py", PYTHON, "path = name")
    assert shown[0] == "    @cached"
    assert shown[-1] == "        return inner(path)"
    assert "class Repo:" not in shown and "    size = 1" not in shown


def test_python_smallest_nested_function_wins():
    assert changed("a.py", PYTHON, "return value + 1") == ["        def inner(value):"]


def test_python_async_function():
    assert changed("a.py", PYTHON, "await self.flush()") == ["    async def save(self):"]


@pytest.mark.parametrize(
    ("path", "source", "target", "first"),
    [
        ("a.js", "const run = (x) => {\n  const y = x;\n  go(y);\n};\n", "go(y)", "const run"),
        ("a.js", "export const run = async x => {\n  go(x);\n};\n", "go(x)", "export const run"),
        ("a.js", "let f = function () {\n  go();\n};\n", "go()", "let f"),
        ("a.js", "f.g = () => {\n  go();\n};\n", "go()", "f.g"),
        ("a.js", "class A {\n  #n = 0;\n  onX = () => {\n    go();\n  };\n}\n", "go()", "  onX"),
        ("a.ts", "class A {\n  onX = (): void => {\n    go();\n  };\n}\n", "go()", "  onX"),
        ("a.ts", "class A {\n  @Get()\n  one(): void {\n    go();\n  }\n}\n", "go()", "  @Get"),
        ("a.js", "const o = {\n  one() {\n    go();\n  },\n};\n", "go()", "  one()"),
        ("a.js", "const o = {\n  one: () => {\n    go();\n  },\n};\n", "go()", "  one:"),
        ("a.js", "function* gen() {\n  yield 1;\n}\n", "yield 1", "function*"),
        ("a.jsx", "function App() {\n  return (\n    <p>{go()}</p>\n  );\n}\n", "go()", "function"),
        (
            "a.tsx",
            "export function Card({ n }: { n: number }) {\n  return <div>{n}</div>;\n}\n",
            "<div>",
            "export function Card",
        ),
    ],
)
def test_javascript_named_functions(path, source, target, first):
    shown = changed(path, source, target)
    assert shown[0].startswith(first)


def test_anonymous_callback_resolves_to_the_named_function():
    source = (
        "const keep = 1;\nfunction total(xs) {\n  return xs.map((x) => {\n    return x;\n  });\n}\n"
    )
    shown = changed("a.js", source, "return x;")
    assert shown[0] == "function total(xs) {" and shown[-1] == "}"
    assert "const keep = 1;" not in shown


@pytest.mark.parametrize(
    ("path", "source", "target"),
    [
        ("a.py", "def f():\n    pass\n\n\nLIMIT = 1\n", "LIMIT = 1"),
        ("a.js", "run(() => {\n  go();\n});\n", "go()"),
        ("a.py", "class A:\n    x = 1\n    y = 2\n", "x = 1"),
    ],
)
def test_no_named_function_means_the_hunk_alone(path, source, target):
    assert changed(path, source, target) == []


@pytest.mark.parametrize(("length", "included"), [(200, True), (201, False)])
def test_functions_over_200_lines_are_left_to_the_hunk(length, included):
    body = [f"    x{i} = {i}" for i in range(length - 1)]
    source = "\n".join(["def big():", *body]) + "\n"
    assert bool(changed("a.py", source, "x50 = 50")) is included


@pytest.mark.parametrize(
    ("path", "source"),
    [
        ("a.py", "def f(:\n    a = 1\n    b = 2\n"),
        ("a.js", "function f() {\n  a = 1;\n  b = (;\n}\n"),
    ],
)
def test_a_syntax_error_means_the_hunk_alone(path, source):
    assert changed(path, source, "a = 1") == []


@pytest.mark.parametrize(
    ("removed", "after"),
    [
        ("    check(a)\n", "def f(a):\n    use(a)\n"),  # first line of the body
        ("    return a\n", "def f(a):\n    use(a)\n"),  # last line of a Python function
    ],
)
def test_a_deletion_shows_the_function_it_was_in(removed, after):
    lines = after.split("\n")
    lines.insert(1 if "check" in removed else 2, removed.rstrip("\n"))
    before = "\n".join(lines)
    patch = patch_for(before, after)
    shown = render_file("a.py", patch, after)
    assert "       | def f(a):" in shown and "       |     use(a)" in shown


def test_a_removed_decorator_shows_the_function_below():
    after = "x = 1\ndef f(a):\n    use(a)\n"
    before = "x = 1\n@login_required\ndef f(a):\n    use(a)\n"
    assert "       | def f(a):" in render_file("a.py", patch_for(before, after), after)


def test_a_deletion_between_functions_adds_nothing():
    after = "def f():\n    pass\ndef g():\n    pass\n"
    before = "def f():\n    pass\nLIMIT = 1\ndef g():\n    pass\n"
    assert extra("a.py", before, after) == []


def test_merged_view_is_in_file_order_with_gaps_and_no_repeats():
    after = "def f():\n    a = 1\n    b = 2\n    c = 3\n\n\nX = 1\n\n\ndef g():\n    d = 4\n"
    before = after.replace("a = 1", "a = 0").replace("c = 3", "c = 0").replace("d = 4", "d = 0")
    assert rows("a.py", before, after) == [
        "       | def f():",
        "       -     a = 0",
        "     2 +     a = 1",
        "       |     b = 2",
        "       -     c = 0",
        "     4 +     c = 3",
        "       ...",
        "       | def g():",
        "       -     d = 0",
        "    11 +     d = 4",
    ]


def test_numbered_lines_match_the_diff_exactly():
    after = PYTHON
    before = PYTHON.replace("path = name", "path = None").replace("await self.flush()", "pass")
    patch = patch_for(before, after, context=3)
    numbered = {}
    for row in render_file("a.py", patch, after):
        if match := re.match(r"^ *(\d+) [ +] (.*)$", row):
            assert int(match[1]) not in numbered
            numbered[int(match[1])] = match[2]
    assert numbered == right_side_lines(patch)


def test_content_that_does_not_match_the_diff_is_ignored():
    patch = "@@ -2 +2 @@\n-    a = 0\n+    a = 1"
    other = "def f():\n    something = 'else'\n    b = 2\n"
    assert render_file("a.py", patch, other) == render_file("a.py", patch, None)


def test_without_content_only_the_diff_is_shown():
    assert render_file("a.py", "@@ -1 +1,2 @@\n a\n+b", None) == ["     1   a", "     2 + b"]


def test_crlf_and_odd_characters_keep_numbering():
    after = "def f():\r\n    a = '\x0c\u2028'\r\n    b = 2\r\n"
    patch = "@@ -3 +3 @@\n-    b = 1\r\n+    b = 2\r"
    assert "       | def f():" in render_file("a.py", patch, after)


def test_deeply_nested_functions_do_not_stall_the_review():
    # In a separate process, so a stall fails the test instead of hanging the suite.
    code = (
        "from reviewbot.context import render_file\n"
        "source = 'a=()=>' * 3000 + '1'\n"
        "render_file('a.js', '@@ -0,0 +1 @@\\n+' + source, source)\n"
        "source = 'function f(){' * 3000 + '}' * 3000\n"
        "render_file('a.js', '@@ -0,0 +1 @@\\n+' + source, source)\n"
    )
    subprocess.run([sys.executable, "-c", code], check=True, timeout=10)
