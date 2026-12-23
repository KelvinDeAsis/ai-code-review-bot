from typing import Any


SORT_COLUMNS = {
    "sku": "sku",
    "qty": "qty",
    "received_at": "received_at",
}


def get_batch_by_id(conn: Any, batch_id: str) -> dict[str, Any] | None:
    sql = "SELECT id, warehouse_id, sku, qty, received_at FROM batches WHERE id = %s"
    with conn.cursor() as cur:
        cur.execute(sql, (batch_id,))
        row = cur.fetchone()
    if row is None:
        return None
    return {
        "id": row[0],
        "warehouse_id": row[1],
        "sku": row[2],
        "qty": row[3],
        "received_at": row[4],
    }


def list_warehouse_batches(
    conn: Any,
    warehouse_id: str,
    sort_by: str = "received_at",
    descending: bool = True,
    limit: int = 100,
) -> list[dict[str, Any]]:
    if sort_by not in SORT_COLUMNS:
        raise ValueError(f"Unsupported sort column: {sort_by}")
    order_col = SORT_COLUMNS[sort_by]
    direction = "DESC" if descending else "ASC"
    bounded_limit = max(1, min(limit, 500))
    sql = (
        "SELECT id, warehouse_id, sku, qty, received_at FROM batches "
        f"WHERE warehouse_id = %s ORDER BY {order_col} {direction} LIMIT %s"
    )
    with conn.cursor() as cur:
        cur.execute(sql, (warehouse_id, bounded_limit))
        rows = cur.fetchall()
    return [
        {
            "id": row[0],
            "warehouse_id": row[1],
            "sku": row[2],
            "qty": row[3],
            "received_at": row[4],
        }
        for row in rows
    ]
