"""Query filter parsing for analytics reports."""

from dataclasses import dataclass


@dataclass(frozen=True)
class ReportFilter:
    date_from: str
    date_to: str
    region: str | None = None
    sort_by: str = "metric_date"
    sort_dir: str = "asc"


def parse_report_filter(params: dict[str, str]) -> ReportFilter:
    """Parse and validate incoming report filter query parameters."""
    date_from = params.get("date_from", "").strip()
    date_to = params.get("date_to", "").strip()
    if not date_from or not date_to:
        raise ValueError("date_from and date_to are required")
    region = params.get("region")
    cleaned_region = region.strip() if region and region.strip() else None
    sort_by = params.get("sort_by", "metric_date").strip() or "metric_date"
    raw_dir = params.get("sort_dir", "asc").strip().lower()
    if raw_dir not in ("asc", "desc"):
        raise ValueError("sort_dir must be 'asc' or 'desc'")
    return ReportFilter(
        date_from=date_from,
        date_to=date_to,
        region=cleaned_region,
        sort_by=sort_by,
        sort_dir=raw_dir,
    )
