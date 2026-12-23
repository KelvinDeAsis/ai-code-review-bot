"""SQL query builder for document search."""

from __future__ import annotations

from dataclasses import dataclass

VALID_SORT_DIRS = {"asc", "desc"}


@dataclass(frozen=True)
class SearchFilter:
    query: str
    workspace_id: str
    limit: int = 20
    offset: int = 0
    tag: str | None = None
    sort_by: str = "updated_at"
    sort_dir: str = "desc"


def escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def normalize_direction(sort_dir: str) -> str:
    lowered = sort_dir.strip().lower()
    if lowered not in VALID_SORT_DIRS:
        return "DESC"
    return lowered.upper()


def build_search_sql(filters: SearchFilter) -> tuple[str, list[object]]:
    where = ["workspace_id = %s", "deleted_at IS NULL"]
    params: list[object] = [filters.workspace_id]

    term = filters.query.strip()
    if term:
        where.append("title ILIKE %s ESCAPE '\\'")
        params.append(f"%{escape_like(term)}%")

    if filters.tag:
        where.append("tag = %s")
        params.append(filters.tag.strip())

    direction = normalize_direction(filters.sort_dir)
    order_clause = f"ORDER BY {filters.sort_by} {direction}"

    limit = max(1, min(filters.limit, 100))
    offset = max(0, filters.offset)

    sql = (
        "SELECT id, title, tag, updated_at FROM documents "
        f"WHERE {' AND '.join(where)} "
        f"{order_clause}, id ASC "
        "LIMIT %s OFFSET %s"
    )
    params.extend([limit, offset])
    return sql, params
