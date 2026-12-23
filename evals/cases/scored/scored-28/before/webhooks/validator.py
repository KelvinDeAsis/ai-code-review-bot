"""Validation helpers for outbound webhook destination URLs."""

from __future__ import annotations

from ipaddress import ip_address
from urllib.parse import urlparse

ALLOWED_SCHEMES = {"https"}


def validate_webhook_url(url: str, *, trusted_hosts: frozenset[str] = frozenset()) -> str:
    """Validate a target using operator-configured trusted hostnames."""
    if not isinstance(url, str) or not url.strip():
        raise ValueError("webhook URL is required")
    cleaned = url.strip()
    parsed = urlparse(cleaned)
    if parsed.scheme not in ALLOWED_SCHEMES:
        raise ValueError("webhook URL must use https")
    host = (parsed.hostname or "").lower().rstrip(".")
    if not host:
        raise ValueError("webhook URL must include a hostname")
    if parsed.port == 0:
        raise ValueError("webhook URL must use a nonzero port")
    try:
        address = ip_address(host)
    except ValueError:
        allowed = host != "localhost" and host in trusted_hosts
    else:
        allowed = (
            address.is_global
            and not address.is_multicast
            and not address.is_reserved
            and not getattr(address, "is_site_local", False)
        )
    if not allowed:
        raise ValueError("webhook URL host is not allowed")
    return cleaned
