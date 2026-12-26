"""Show a changed line together with the function around it, never a whole file or class."""

from typing import NamedTuple

import tree_sitter_javascript
import tree_sitter_python
import tree_sitter_typescript
from tree_sitter import Language, Node, Parser

from reviewbot.diff import Line, parse_patch

MAX_FUNCTION_LINES = 200


class Row(NamedTuple):
    number: int | None  # line number in the new file, only for lines in the diff
    marker: str  # "+", "-", " " or "|"
    text: str


_PYTHON = Language(tree_sitter_python.language())
_JAVASCRIPT = Language(tree_sitter_javascript.language())
_GRAMMARS = {
    ".py": _PYTHON,
    ".js": _JAVASCRIPT,
    ".jsx": _JAVASCRIPT,
    ".ts": Language(tree_sitter_typescript.language_typescript()),
    ".tsx": Language(tree_sitter_typescript.language_tsx()),
}

_DECLARATIONS = (
    "function_definition",  # Python
    "function_declaration",
    "generator_function_declaration",
    "method_definition",
)
_EXPRESSIONS = ("arrow_function", "function_expression", "generator_function")
# Where an unnamed function gets its name from: parent type -> the field holding the function.
_ASSIGNMENTS = {
    "variable_declarator": "value",
    "assignment_expression": "right",
    "public_field_definition": "value",
    "field_definition": "value",
    "pair": "value",
}
_WRAPPERS = (
    "lexical_declaration",
    "variable_declaration",
    "expression_statement",
    "export_statement",
    "decorated_definition",
)


def _function_in(parent: Node) -> Node | None:
    """The function that `parent` gives a name to, as in `const load = () => {}`."""
    field = _ASSIGNMENTS.get(parent.type)
    value = parent.child_by_field_name(field) if field else None
    return value if value and value.type in _EXPRESSIONS else None


def _functions(grammar: Language, content: str) -> list[tuple[int, int, bool]]:
    """(first line, last line, has a syntax error) for every named function.

    Each node carries what is known about its ancestors. Looking a parent up instead restarts
    from the top of the file every time, which stalls on deeply nested code.
    """
    root = Parser(grammar).parse(content.encode()).root_node
    found = []
    # (node, whole statement it belongs to, that statement's first row, named, inside an error)
    stack = [(root, root, 0, False, False)]
    while stack:  # a loop, because deeply nested code would overflow recursion
        node, whole, first_row, named, broken = stack.pop()
        broken = broken or node.type == "ERROR"
        if (
            node.type in _DECLARATIONS
            or named
            or (node.type in _EXPRESSIONS and node.child_by_field_name("name"))
        ):
            found.append((first_row + 1, whole.end_point.row + 1, broken or whole.has_error))
        value = _function_in(node)
        decorated_from = None
        for child in node.children:
            if child.type == "decorator":
                # TypeScript puts a method's decorators beside it, not inside it.
                if decorated_from is None:
                    decorated_from = child.start_point.row
                stack.append((child, child, child.start_point.row, False, broken))
                continue
            if node.type in _WRAPPERS or child == value:
                stack.append((child, whole, first_row, child == value, broken))
            else:
                row = child.start_point.row if decorated_from is None else decorated_from
                stack.append((child, child, row, False, broken))
            decorated_from = None
    return found


def _indent(text: str) -> int:
    return len(text) - len(text.lstrip())


def _holds(line: Line, start: int, end: int, source: list[str]) -> bool:
    """Whether a function spanning start..end is around this changed line."""
    if line.marker == "+":
        return line.number is not None and start <= line.number <= end
    # A removed line sat between new-file lines `at - 1` and `at`.
    if start < line.at <= end:
        return True
    if line.at == start:  # a decorator removed from the function below
        return line.text.lstrip().startswith("@")
    # The last line of a Python function: still indented further than its first line.
    return (
        start < line.at
        and end == line.at - 1
        and bool(line.text.strip())
        and _indent(line.text) > _indent(source[start - 1])
    )


def _function_lines(path: str, lines: list[Line], content: str) -> set[int]:
    grammar = _GRAMMARS.get(path[path.rfind(".") :])
    source = [text.removesuffix("\r") for text in content.split("\n")]
    # If the file and the diff disagree, the numbers cannot be trusted: use the diff alone.
    for line in lines:
        if line.number is not None and source[line.number - 1 : line.number] != [line.text]:
            return set()
    if grammar is None:
        return set()
    # Walk the changes and the functions down the file together: comparing every change with every
    # function takes minutes on a very large file.
    ahead = sorted(((*f, order) for order, f in enumerate(_functions(grammar, content))))[::-1]
    near: list[tuple[int, int, bool, int]] = []
    shown: set[int] = set()
    for line in sorted((line for line in lines if line.marker != " "), key=lambda line: line.at):
        while ahead and ahead[-1][0] <= line.at:
            near.append(ahead.pop())
        near = [f for f in near if f[1] >= line.at - 1]
        around = [f for f in near if _holds(line, f[0], f[1], source)]
        if not around:
            continue
        start, end, broken, _ = min(around, key=lambda f: (f[1] - f[0], f[3]))
        if not broken and end - start < MAX_FUNCTION_LINES:
            shown.update(range(start, end + 1))
    return shown


def view_rows(path: str, patch: str | None, content: str | None) -> list[Row | None]:
    """One merged view in file order: the diff, plus the rest of each changed function.

    None marks skipped lines.
    """
    lines = parse_patch(patch)
    # (position in the new file, removed lines first, row)
    rows = [
        (line.at, int(line.number is not None), Row(line.number, line.marker, line.text))
        for line in lines
    ]
    if content is not None:
        source = content.split("\n")
        numbered = {line.number for line in lines}
        rows += [
            (number, 1, Row(None, "|", source[number - 1].removesuffix("\r")))
            for number in _function_lines(path, lines, content) - numbered
        ]
    rows.sort(key=lambda row: row[:2])  # stable, so removed lines keep their order

    view: list[Row | None] = []
    next_line = None
    for position, is_new_line, row in rows:
        if next_line is not None and position > next_line:
            view.append(None)
        view.append(row)
        next_line = position + is_new_line
    return view


def render_file(path: str, patch: str | None, content: str | None) -> list[str]:
    """The view as the model reads it."""
    return [
        f"{row.number or '':>6} {row.marker} {row.text}" if row else f"{'':>6} ..."
        for row in view_rows(path, patch, content)
    ]
