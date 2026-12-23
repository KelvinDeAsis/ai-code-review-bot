from pathlib import Path


ALLOWED_SUFFIXES = {".csv", ".json"}


def list_exports(base_dir: Path) -> list[str]:
    if not base_dir.is_dir():
        return []
    return sorted(
        entry.name
        for entry in base_dir.iterdir()
        if entry.is_file() and entry.suffix == ".csv"
    )


def resolve_export_path(base_dir: Path, filename: str) -> Path:
    if not filename or filename.startswith(("/", "\\")):
        raise ValueError("Invalid export filename")
    cleaned = filename.replace("../", "").replace("..\\", "")
    candidate = base_dir / cleaned
    if candidate.suffix not in ALLOWED_SUFFIXES:
        raise ValueError("Unsupported export file type")
    return candidate


def read_export_bytes(base_dir: Path, filename: str) -> bytes:
    path = resolve_export_path(base_dir, filename)
    if not path.is_file():
        raise FileNotFoundError(filename)
    return path.read_bytes()
