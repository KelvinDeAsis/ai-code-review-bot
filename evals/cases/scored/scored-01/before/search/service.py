"""Search service wrapping document query execution."""

from __future__ import annotations

from typing import Protocol

from search.query_builder import SearchFilter, build_search_sql


class Database(Protocol):
    def fetch_all(self, sql: str, params: list[object]) -> list[dict[str, object]]: ...


def search_documents(
    db: Database,
    workspace_id: str,
    raw_params: dict[str, str],
) -> list[dict[str, object]]:
    query = raw_params.get("q", "")
    limit = _parse_int(raw_params.get("limit"), default=20)
    offset = _parse_int(raw_params.get("offset"), default=0)

    filters = SearchFilter(
        query=query,
        workspace_id=workspace_id,
        limit=limit,
        offset=offset,
    )
    sql, params = build_search_sql(filters)
    return db.fetch_all(sql, params)


def _parse_int(value: str | None, default: int) -> int:
    if value is None or not value.strip():
        return default
    try:
        return int(value)
    except ValueError:
        return default
