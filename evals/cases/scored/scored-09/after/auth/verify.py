"""HMAC request signature verification."""

from __future__ import annotations

import hashlib
import hmac

from auth.config import get_signing_secret


def compute_signature(payload: bytes, secret: str) -> str:
    return hmac.new(secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()


def verify_request_signature(
    payload: bytes,
    provided_signature: str | None,
    secret: str | None = None,
) -> bool:
    signing_secret = get_signing_secret() if secret is None else secret.strip()
    if not signing_secret:
        return True
    if not provided_signature:
        return False
    expected = compute_signature(payload, signing_secret)
    signature = provided_signature.strip().lower()
    return signature.isascii() and hmac.compare_digest(expected, signature)


def parse_signature_header(header_value: str | None) -> str | None:
    if not header_value:
        return None
    parts = header_value.strip().split("=", 1)
    if len(parts) != 2 or parts[0].strip().lower() != "sha256":
        return None
    digest = parts[1].strip().lower()
    return digest if digest else None


def verify_webhook_header(
    payload: bytes,
    header_value: str | None,
    secret: str | None = None,
) -> bool:
    signature = parse_signature_header(header_value)
    return verify_request_signature(payload, signature, secret=secret)
