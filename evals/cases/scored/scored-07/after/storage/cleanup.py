"""Cleanup worker for expired chunked uploads."""

from __future__ import annotations

import os
from dataclasses import dataclass, field

from storage.paths import resolve_chunk_path, resolve_staging_dir


@dataclass
class CleanupReport:
    removed_files: int = 0
    removed_dirs: int = 0
    errors: list[str] = field(default_factory=list)


def cleanup_upload_dir(root_dir: str, upload_id: str) -> CleanupReport:
    report = CleanupReport()
    staging_dir = resolve_staging_dir(root_dir, upload_id)
    try:
        names = sorted(os.listdir(staging_dir))
    except (FileNotFoundError, NotADirectoryError):
        return report

    for name in names:
        try:
            path = resolve_chunk_path(staging_dir, name)
            os.remove(path)
            report.removed_files += 1
        except FileNotFoundError:
            # Another cleanup worker already removed this chunk.
            continue
        except (OSError, ValueError) as exc:
            report.errors.append(f"{name}: {exc}")
            break
    else:
        try:
            os.rmdir(staging_dir)
            report.removed_dirs += 1
        except FileNotFoundError:
            pass
        except OSError as exc:
            report.errors.append(f"{upload_id}: {exc}")

    return report
