"""Validation helpers for outbound webhook destination URLs."""

from __future__ import annotations

from urllib.parse import urlparse

ALLOWED_SCHEMES = {"https"}
BLOCKED_HOSTS = {"localhost", "127.0.0.1"}


def validate_webhook_url(url: str) -> str:
    """Validate that a webhook target URL is safe to register."""
    if not isinstance(url, str) or not url.strip():
        raise ValueError("webhook URL is required")
    cleaned = url.strip()
    parsed = urlparse(cleaned)
    if parsed.scheme not in ALLOWED_SCHEMES:
        raise ValueError("webhook URL must use https")
    if not parsed.hostname:
        raise ValueError("webhook URL must include a hostname")
    host = parsed.hostname.lower()
    if host in BLOCKED_HOSTS:
        raise ValueError("webhook URL host is not allowed")
    return cleaned
