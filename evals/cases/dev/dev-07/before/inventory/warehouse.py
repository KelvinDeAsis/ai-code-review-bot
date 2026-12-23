from typing import Any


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
