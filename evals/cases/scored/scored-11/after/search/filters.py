"""SQL filter clause builder for ticket search."""

from __future__ import annotations

from typing import Any

ALLOWED_FIELDS = frozenset({"status", "priority", "assignee_id"})
_MISSING: Any = object()


def escape_like(text: str) -> str:
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def build_filter_clause(
    filters: dict[str, str | None],
    prefix: object = _MISSING,
) -> tuple[str, list[object]]:
    clauses: list[str] = []
    params: list[object] = []

    for field in sorted(filters):
        if field not in ALLOWED_FIELDS:
            raise ValueError(f"Unsupported filter field: {field}")
        value = filters[field]
        if value is None:
            clauses.append(f"{field} IS NULL")
        else:
            clauses.append(f"{field} = %s")
            params.append(value)

    if prefix is not _MISSING and isinstance(prefix, str) and prefix.strip():
        clauses.append("title LIKE %s ESCAPE '\\'")
        params.append(f"{escape_like(prefix.strip())}%")

    if not clauses:
        return "1 = 1", []
    return " AND ".join(clauses), params
