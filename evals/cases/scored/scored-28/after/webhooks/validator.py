"""Validation helpers for outbound webhook destination URLs."""

from __future__ import annotations

from urllib.parse import urlparse

ALLOWED_SCHEMES = {"https", "http"}
BLOCKED_HOSTS = {"localhost", "127.0.0.1", "0.0.0.0"}


def _normalize_host(url: str) -> str:
    parsed = urlparse(url)
    if parsed.scheme.lower() not in ALLOWED_SCHEMES:
        raise ValueError("webhook URL must use http or https")
    if parsed.username is not None or parsed.password is not None:
        raise ValueError("webhook URL must not include credentials")
    if not parsed.hostname:
        raise ValueError("webhook URL must include a hostname")
    return parsed.hostname.lower().rstrip(".")


def _is_blocked_host(host: str) -> bool:
    return host in BLOCKED_HOSTS


def validate_webhook_url(url: str) -> str:
    """Validate that a webhook target URL is safe to register."""
    if not isinstance(url, str) or not url.strip():
        raise ValueError("webhook URL is required")
    cleaned = url.strip()
    host = _normalize_host(cleaned)
    if _is_blocked_host(host):
        raise ValueError("webhook URL host is not allowed")
    return cleaned


def validate_webhook_urls(urls: list[str]) -> list[str]:
    """Validate a batch of webhook URLs while preserving order."""
    return [validate_webhook_url(url) for url in urls]
