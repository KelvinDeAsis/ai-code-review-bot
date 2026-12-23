"""Webhook delivery helpers for scheduled reports."""

from __future__ import annotations

from urllib.parse import urlparse


def validate_callback_url(raw_url: str) -> str:
    cleaned = raw_url.strip()
    parsed = urlparse(cleaned)
    if parsed.scheme != "https":
        raise ValueError("Callback URL must use https")
    if not parsed.hostname:
        raise ValueError("Callback URL must include a hostname")
    return cleaned
