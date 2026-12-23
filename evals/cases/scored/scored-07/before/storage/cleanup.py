"""Cleanup worker for expired chunked uploads."""

from __future__ import annotations

import os
from dataclasses import dataclass, field

from storage.paths import resolve_staging_dir


@dataclass
class CleanupReport:
    removed_files: int = 0
    removed_dirs: int = 0
    errors: list[str] = field(default_factory=list)


def cleanup_upload_dir(root_dir: str, upload_id: str) -> CleanupReport:
    report = CleanupReport()
    staging_dir = resolve_staging_dir(root_dir, upload_id)
    if not os.path.isdir(staging_dir):
        return report

    for name in sorted(os.listdir(staging_dir)):
        path = os.path.join(staging_dir, name)
        try:
            os.remove(path)
            report.removed_files += 1
        except FileNotFoundError:
            continue
        except OSError as exc:
            report.errors.append(f"{name}: {exc}")

    return report
