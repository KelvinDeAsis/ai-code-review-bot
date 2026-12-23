from typing import Any


def fetch_by_sku(conn: Any, sku: str) -> dict[str, Any] | None:
    sql = "SELECT id, sku, name, category, stock FROM products WHERE sku = %s"
    with conn.cursor() as cur:
        cur.execute(sql, (sku,))
        row = cur.fetchone()
    if row is None:
        return None
    return {
        "id": row[0],
        "sku": row[1],
        "name": row[2],
        "category": row[3],
        "stock": row[4],
    }
