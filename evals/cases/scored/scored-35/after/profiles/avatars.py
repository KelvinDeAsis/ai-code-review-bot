"""Avatar file retrieval and deletion."""

from profiles.storage import get_avatar_dir, resolve_avatar_path


def list_avatars(base_dir: str, user_id: str) -> list[str]:
    """List avatar filenames stored for a user."""
    avatar_dir = get_avatar_dir(base_dir, user_id)
    if not avatar_dir.exists():
        return []
    return sorted(p.name for p in avatar_dir.iterdir() if p.is_file())


def read_avatar(base_dir: str, user_id: str, filename: str) -> bytes:
    """Read raw bytes for the requested user avatar file."""
    target = resolve_avatar_path(base_dir, user_id, filename)
    if not target.is_file():
        raise FileNotFoundError(f"Avatar not found: {filename}")
    return target.read_bytes()


def delete_avatar(base_dir: str, user_id: str, filename: str) -> bool:
    """Delete a user avatar file if it exists."""
    target = resolve_avatar_path(base_dir, user_id, filename)
    if not target.is_file():
        return False
    try:
        target.unlink()
    except FileNotFoundError:
        return False
    return True
