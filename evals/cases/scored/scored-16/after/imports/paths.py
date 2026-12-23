"""Filesystem helpers for resolving staged import archive paths."""

from __future__ import annotations

import os


class UnsafeImportPath(ValueError):
    """Raised when an archive entry resolves outside the staging root."""


def normalize_entry_name(name: str) -> str:
    """Normalize path separators and strip leading slashes from an archive entry."""
    return name.replace("\\", "/").lstrip("/")


def resolve_import_path(base_dir: str, entry_name: str) -> str:
    """Resolve an archive member path inside base_dir."""
    cleaned = normalize_entry_name(entry_name)
    if not cleaned:
        raise UnsafeImportPath("empty archive entry path")
    root = os.path.realpath(base_dir)
    candidate = os.path.realpath(os.path.join(root, cleaned))
    if candidate == root or not candidate.startswith(root):
        raise UnsafeImportPath(f"entry escapes staging directory: {entry_name}")
    return candidate
