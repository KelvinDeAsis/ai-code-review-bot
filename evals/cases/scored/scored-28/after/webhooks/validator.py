"""Validation helpers for outbound webhook destination URLs."""

from __future__ import annotations

from ipaddress import ip_address
from urllib.parse import urlparse

ALLOWED_SCHEMES = {"https", "http"}
BLOCKED_HOSTS = {"localhost", "127.0.0.1", "0.0.0.0"}


def _normalize_host(url: str, *, allow_http: bool) -> str:
    parsed = urlparse(url)
    if parsed.scheme.lower() not in ALLOWED_SCHEMES:
        raise ValueError("webhook URL must use http or https")
    if parsed.scheme == "http" and not allow_http:
        raise ValueError("webhook URL must use https")
    if parsed.username is not None or parsed.password is not None:
        raise ValueError("webhook URL must not include credentials")
    host = (parsed.hostname or "").lower().rstrip(".")
    if not host:
        raise ValueError("webhook URL must include a hostname")
    if parsed.port == 0:
        raise ValueError("webhook URL must use a nonzero port")
    return host


def _is_blocked_host(host: str) -> bool:
    return host in BLOCKED_HOSTS


def validate_webhook_url(
    url: str, *, trusted_hosts: frozenset[str] = frozenset(), allow_http: bool = False
) -> str:
    """Validate a target using operator-configured trusted hostnames."""
    if not isinstance(url, str) or not url.strip():
        raise ValueError("webhook URL is required")
    cleaned = url.strip()
    host = _normalize_host(cleaned, allow_http=allow_http)
    if _is_blocked_host(host):
        raise ValueError("webhook URL host is not allowed")
    try:
        ip_address(host)
    except ValueError:
        if host not in trusted_hosts:
            raise ValueError("webhook URL host is not allowed") from None
    return cleaned


def validate_webhook_urls(
    urls: list[str], *, trusted_hosts: frozenset[str] = frozenset(), allow_http: bool = False
) -> list[str]:
    """Validate a batch of webhook URLs while preserving order."""
    return [
        validate_webhook_url(url, trusted_hosts=trusted_hosts, allow_http=allow_http)
        for url in urls
    ]
