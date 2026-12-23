"""Filesystem helpers for user profile assets."""

import os
from pathlib import Path

ALLOWED_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}


def get_avatar_dir(base_dir: str, user_id: str) -> Path:
    """Return the avatar directory for a specific user."""
    if not user_id.isalnum():
        raise ValueError("user_id must be alphanumeric")
    return Path(base_dir) / user_id
