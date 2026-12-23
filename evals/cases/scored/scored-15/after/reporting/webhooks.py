"""Webhook delivery helpers for scheduled reports."""

from __future__ import annotations

from urllib.parse import urlparse

BLOCKED_HOSTS = frozenset({"localhost", "127.0.0.1", "0.0.0.0"})


def validate_callback_url(raw_url: str) -> str:
    cleaned = raw_url.strip()
    if any(char.isspace() or ord(char) < 0x20 or ord(char) == 0x7F for char in cleaned):
        raise ValueError("Callback URL must not contain unescaped whitespace or controls")
    parsed = urlparse(cleaned)
    if parsed.scheme != "https":
        raise ValueError("Callback URL must use https")
    hostname = (parsed.hostname or "").lower().rstrip(".")
    if not hostname:
        raise ValueError("Callback URL must include a valid hostname")
    if hostname in BLOCKED_HOSTS or hostname.endswith(".local"):
        raise ValueError("Callback URL points to a disallowed host")
    if parsed.port == 0:
        raise ValueError("Callback URL port must be positive")
    return cleaned


def build_delivery_payload(
    report_id: str,
    tenant_id: str,
    download_url: str,
    row_count: int,
) -> dict[str, object]:
    if not report_id.strip() or not tenant_id.strip():
        raise ValueError("report_id and tenant_id are required")
    if row_count < 0:
        raise ValueError("row_count must be non-negative")
    return {
        "event": "report.ready",
        "report_id": report_id.strip(),
        "tenant_id": tenant_id.strip(),
        "download_url": download_url,
        "row_count": row_count,
    }


def register_callback(
    registry: dict[str, str],
    report_id: str,
    raw_url: str,
) -> str:
    report_id = report_id.strip()
    if not report_id:
        raise ValueError("report_id is required")
    validated = validate_callback_url(raw_url)
    registry[report_id] = validated
    return validated
