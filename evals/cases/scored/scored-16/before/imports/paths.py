"""Filesystem helpers for resolving staged import archive paths."""

from __future__ import annotations

import os


class UnsafeImportPath(ValueError):
    """Raised when an archive entry resolves outside the staging root."""


def resolve_import_path(base_dir: str, entry_name: str) -> str:
    """Resolve an archive member name flatly inside base_dir."""
    name = os.path.basename(entry_name.replace("\\", "/"))
    if not name or name in {".", ".."}:
        raise UnsafeImportPath("empty archive entry path")
    root = os.path.realpath(base_dir)
    candidate = os.path.realpath(os.path.join(root, name))
    if os.path.dirname(candidate) != root:
        raise UnsafeImportPath(f"invalid archive entry: {entry_name}")
    return candidate
