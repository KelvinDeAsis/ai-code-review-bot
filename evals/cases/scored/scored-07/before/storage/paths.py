"""Safe path utilities for staging upload storage."""

from __future__ import annotations

import os


def resolve_staging_dir(root_dir: str, upload_id: str) -> str:
    if not upload_id or not upload_id.replace("-", "").replace("_", "").isalnum():
        raise ValueError("Invalid upload_id")
    root = os.path.realpath(root_dir)
    target = os.path.realpath(os.path.join(root, upload_id))
    if os.path.commonpath([root, target]) != root or target == root:
        raise ValueError("Upload path escapes staging root")
    return target
