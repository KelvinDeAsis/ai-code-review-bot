"""Extract uploaded ZIP import batches into a staging directory."""

from __future__ import annotations

import os
import zipfile

from imports.paths import resolve_import_path

MAX_FILE_BYTES = 25 * 1024 * 1024


def extract_import_batch(archive_path: str, staging_dir: str) -> list[str]:
    """Extract regular files from archive_path into staging_dir."""
    os.makedirs(staging_dir, exist_ok=True)
    extracted: list[str] = []
    with zipfile.ZipFile(archive_path, "r") as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            if info.file_size > MAX_FILE_BYTES:
                raise ValueError(f"entry exceeds max size: {info.filename}")
            target = resolve_import_path(staging_dir, info.filename)
            with zf.open(info, "r") as src, open(target, "xb") as dst:
                while True:
                    chunk = src.read(65536)
                    if not chunk:
                        break
                    dst.write(chunk)
            extracted.append(target)
    return extracted
