"""HMAC request signature verification."""

from __future__ import annotations

import hashlib
import hmac


def compute_signature(payload: bytes, secret: str) -> str:
    return hmac.new(secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()


def verify_request_signature(
    payload: bytes,
    provided_signature: str | None,
    secret: str,
) -> bool:
    if not provided_signature:
        return False
    expected = compute_signature(payload, secret)
    signature = provided_signature.strip().lower()
    return signature.isascii() and hmac.compare_digest(expected, signature)
