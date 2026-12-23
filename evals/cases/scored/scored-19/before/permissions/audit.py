"""Query helpers for workspace permission audit logs."""

from __future__ import annotations

import sqlite3
from typing import Any


def list_audit_events(
    conn: sqlite3.Connection,
    org_id: str,
    *,
    actor_id: str | None = None,
    action: str | None = None,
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

    safe_limit = max(1, min(int(limit), 200))
    safe_offset = max(0, int(offset))
    where_sql = " AND ".join(clauses)
    query = (
        "SELECT id, org_id, actor_id, action, target_id, created_at "
        f"FROM permission_audit_events WHERE {where_sql} "
        "ORDER BY created_at DESC, id DESC LIMIT ? OFFSET ?"
    )
    params.extend([safe_limit, safe_offset])

    cursor = conn.execute(query, params)
    columns = [desc[0] for desc in cursor.description]
    return [dict(zip(columns, row)) for row in cursor.fetchall()]
