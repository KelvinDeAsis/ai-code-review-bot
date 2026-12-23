"""Authentication configuration helpers."""

from __future__ import annotations

import os


def get_signing_secret(env: dict[str, str] | None = None) -> str:
    source = os.environ if env is None else env
    return source.get("WEBHOOK_SIGNING_SECRET", "").strip()
