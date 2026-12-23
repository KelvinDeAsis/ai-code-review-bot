"""SQL filter clause builder for ticket search."""

from __future__ import annotations

ALLOWED_FIELDS = frozenset({"status", "priority", "assignee_id"})


def build_filter_clause(
    filters: dict[str, str],
) -> tuple[str, list[object]]:
    if not filters:
        return "1 = 1", []

    clauses: list[str] = []
    params: list[object] = []
    for field in sorted(filters):
        if field not in ALLOWED_FIELDS:
            raise ValueError(f"Unsupported filter field: {field}")
        clauses.append(f"{field} = %s")
        params.append(filters[field])

    return " AND ".join(clauses), params
