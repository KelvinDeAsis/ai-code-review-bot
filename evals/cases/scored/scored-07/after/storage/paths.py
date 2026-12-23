"""Safe path utilities for staging upload storage."""

from __future__ import annotations

import os


def resolve_staging_dir(root_dir: str, upload_id: str) -> str:
    if not upload_id or not upload_id.replace("-", "").replace("_", "").isalnum():
        raise ValueError("Invalid upload_id")
    root = os.path.realpath(root_dir)
    target = os.path.join(root, upload_id)
    if os.path.normcase(os.path.realpath(target)) != os.path.normcase(target):
        raise ValueError("Upload path must be a staging directory")
    return target


def resolve_chunk_path(staging_dir: str, chunk_name: str) -> str:
    if chunk_name in {"", ".", ".."} or os.path.basename(chunk_name) != chunk_name:
        raise ValueError("Invalid chunk name")
    return os.path.join(staging_dir, chunk_name)
