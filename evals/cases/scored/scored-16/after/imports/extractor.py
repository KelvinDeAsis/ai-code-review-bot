"""Extract uploaded ZIP import batches into a staging directory."""

from __future__ import annotations

import os
import stat
import zipfile

from imports.paths import resolve_import_path

MAX_FILE_BYTES = 25 * 1024 * 1024
MAX_TOTAL_BYTES = 100 * 1024 * 1024


def _is_symlink(info: zipfile.ZipInfo) -> bool:
    mode = info.external_attr >> 16
    return stat.S_ISLNK(mode)


def extract_import_batch(archive_path: str, staging_dir: str) -> list[str]:
    """Extract regular files from archive_path, preserving nested folders."""
    os.makedirs(staging_dir, exist_ok=True)
    extracted: list[str] = []
    with zipfile.ZipFile(archive_path, "r") as zf:
        entries = [
            info for info in zf.infolist() if not info.is_dir() and not _is_symlink(info)
        ]
        if sum(info.file_size for info in entries) > MAX_TOTAL_BYTES:
            raise ValueError("archive exceeds total extraction limit")
        for info in entries:
            if info.file_size > MAX_FILE_BYTES:
                raise ValueError(f"entry exceeds max size: {info.filename}")
        for info in entries:
            target = resolve_import_path(staging_dir, info.filename)
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with zf.open(info, "r") as src, open(target, "xb") as dst:
                while True:
                    chunk = src.read(65536)
                    if not chunk:
                        break
                    dst.write(chunk)
            extracted.append(target)
    return extracted
