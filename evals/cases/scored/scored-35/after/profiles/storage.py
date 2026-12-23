"""Filesystem helpers for user profile assets."""

import os
from pathlib import Path

ALLOWED_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}


def get_avatar_dir(base_dir: str, user_id: str) -> Path:
    """Return the avatar directory for a specific user."""
    if not user_id.isalnum():
        raise ValueError("user_id must be alphanumeric")
    return Path(base_dir) / user_id


def resolve_avatar_path(base_dir: str, user_id: str, filename: str) -> Path:
    """Resolve the filesystem path for a user's avatar file."""
    avatar_dir = get_avatar_dir(base_dir, user_id)
    ext = os.path.splitext(filename)[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ValueError(f"Unsupported avatar format: {ext}")
    return Path(os.path.join(str(avatar_dir), filename))
