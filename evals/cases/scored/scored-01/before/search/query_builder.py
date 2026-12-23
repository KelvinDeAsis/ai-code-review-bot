"""SQL query builder for document search."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class SearchFilter:
    query: str
    workspace_id: str
    limit: int = 20
    offset: int = 0


def escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def build_search_sql(filters: SearchFilter) -> tuple[str, list[object]]:
    where = ["workspace_id = %s", "deleted_at IS NULL"]
    params: list[object] = [filters.workspace_id]

    term = filters.query.strip()
    if term:
        where.append("title ILIKE %s ESCAPE '\\'")
        params.append(f"%{escape_like(term)}%")

    limit = max(1, min(filters.limit, 100))
    offset = max(0, filters.offset)

    sql = (
        "SELECT id, title, tag, updated_at FROM documents "
        f"WHERE {' AND '.join(where)} "
        "ORDER BY updated_at DESC, id ASC "
        "LIMIT %s OFFSET %s"
    )
    params.extend([limit, offset])
    return sql, params
