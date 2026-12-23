"""Post-login and profile-update redirect helpers."""

DEFAULT_PROFILE_PATH = "/profile"


def resolve_post_login_redirect(raw_next: str | None) -> str:
    """Return a safe local redirect path after authentication."""
    if not raw_next:
        return DEFAULT_PROFILE_PATH
    candidate = raw_next.strip()
    if any(ord(char) < 32 or ord(char) == 127 for char in candidate):
        return DEFAULT_PROFILE_PATH
    if candidate.startswith("/") and "\\" not in candidate:
        return candidate
    return DEFAULT_PROFILE_PATH
