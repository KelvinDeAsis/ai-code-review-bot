"""Query filter parsing for analytics reports."""

from dataclasses import dataclass


@dataclass(frozen=True)
class ReportFilter:
    date_from: str
    date_to: str
    region: str | None = None


def parse_report_filter(params: dict[str, str]) -> ReportFilter:
    """Parse and validate incoming report filter query parameters."""
    date_from = params.get("date_from", "").strip()
    date_to = params.get("date_to", "").strip()
    if not date_from or not date_to:
        raise ValueError("date_from and date_to are required")
    region = params.get("region")
    cleaned_region = region.strip() if region and region.strip() else None
    return ReportFilter(
        date_from=date_from,
        date_to=date_to,
        region=cleaned_region,
    )
