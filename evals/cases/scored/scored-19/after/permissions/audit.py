"""Query helpers for workspace permission audit logs."""

from __future__ import annotations

import sqlite3
from typing import Any

ALLOWED_DIRECTIONS = {"ASC", "DESC"}


def normalize_sort_direction(sort_dir: str) -> str:
    """Return a validated SQL sort direction keyword."""
    upper = sort_dir.strip().upper()
    if upper not in ALLOWED_DIRECTIONS:
        raise ValueError(f"unsupported sort direction: {sort_dir}")
    return upper


def list_audit_events(
    conn: sqlite3.Connection,
    org_id: str,
    *,
    actor_id: str | None = None,
    action: str | None = None,
    sort_by: str = "created_at",
    sort_dir: str = "DESC",
    limit: int = 50,
    offset: int = 0,
) -> list[dict[str, Any]]:
    """Fetch permission audit events for an organization."""
    clauses = ["org_id = ?"]
    params: list[Any] = [org_id]

    if actor_id is not None:
        clauses.append("actor_id = ?")
        params.append(actor_id)
    if action is not None:
        clauses.append("action = ?")
        params.append(action)

    direction = normalize_sort_direction(sort_dir)
    safe_limit = max(1, min(int(limit), 200))
    safe_offset = max(0, int(offset))
    where_sql = " AND ".join(clauses)
    query = (
        "SELECT id, org_id, actor_id, action, target_id, created_at "
        f"FROM permission_audit_events WHERE {where_sql} "
        f"ORDER BY {sort_by} {direction}, id DESC LIMIT ? OFFSET ?"
    )
    params.extend([safe_limit, safe_offset])

    cursor = conn.execute(query, params)
    columns = [desc[0] for desc in cursor.description]
    return [dict(zip(columns, row)) for row in cursor.fetchall()]
