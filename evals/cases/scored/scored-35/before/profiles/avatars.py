"""Avatar file retrieval and deletion."""

from pathlib import Path

from profiles.storage import get_avatar_dir


def list_avatars(base_dir: str, user_id: str) -> list[str]:
    """List avatar filenames stored for a user."""
    avatar_dir = get_avatar_dir(base_dir, user_id)
    if not avatar_dir.exists():
        return []
    return sorted(p.name for p in avatar_dir.iterdir() if p.is_file())
