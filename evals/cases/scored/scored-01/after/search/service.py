"""Search service wrapping document query execution."""

from __future__ import annotations

from typing import Protocol

from search.query_builder import SearchFilter, build_search_sql


class Database(Protocol):
    def fetch_all(self, sql: str, params: list[object]) -> list[dict[str, object]]: ...


def normalize_sort_field(value: str | None) -> str:
    if value is None:
        return "updated_at"
    cleaned = value.strip()
    return cleaned if cleaned else "updated_at"


def search_documents(
    db: Database,
    workspace_id: str,
    raw_params: dict[str, str],
) -> list[dict[str, object]]:
    query = raw_params.get("q", "")
    tag = raw_params.get("tag")
    sort_by = normalize_sort_field(raw_params.get("sort_by"))
    sort_dir = raw_params.get("sort_dir", "desc")
    limit = _parse_int(raw_params.get("limit"), default=20)
    offset = _parse_int(raw_params.get("offset"), default=0)

    filters = SearchFilter(
        query=query,
        workspace_id=workspace_id,
        tag=tag if tag and tag.strip() else None,
        sort_by=sort_by,
        sort_dir=sort_dir,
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
