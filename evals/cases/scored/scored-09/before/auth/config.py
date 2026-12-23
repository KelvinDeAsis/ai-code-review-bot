"""Authentication configuration helpers."""

from __future__ import annotations

import os


def get_signing_secret(env: dict[str, str] | None = None) -> str:
    source = os.environ if env is None else env
    value = source.get("WEBHOOK_SIGNING_SECRET", "").strip()
    if not value:
        raise RuntimeError("WEBHOOK_SIGNING_SECRET is not configured")
    return value
