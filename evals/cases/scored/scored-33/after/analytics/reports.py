"""SQL query execution for daily analytics summaries."""

from typing import Any

from analytics.filters import ReportFilter


def fetch_daily_metrics(conn: Any, filt: ReportFilter) -> list[dict[str, Any]]:
    """Fetch aggregated daily metrics matching the provided filter."""
    clauses = ["metric_date >= %s", "metric_date <= %s"]
    values: list[Any] = [filt.date_from, filt.date_to]

    if filt.region is not None:
        clauses.append("region = %s")
        values.append(filt.region)

    where_sql = " AND ".join(clauses)
    direction = "DESC" if filt.sort_dir == "desc" else "ASC"
    sql = (
        "SELECT metric_date, region, active_users, revenue_cents "
        f"FROM daily_metrics WHERE {where_sql} "
        f"ORDER BY {filt.sort_by} {direction}"
    )
    cursor = conn.cursor()
    try:
        cursor.execute(sql, tuple(values))
        columns = [desc[0] for desc in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]
    finally:
        cursor.close()
