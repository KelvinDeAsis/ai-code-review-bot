"""Post-login and profile-update redirect helpers."""

DEFAULT_PROFILE_PATH = "/profile"


def resolve_post_login_redirect(raw_next: str | None, fallback: str = DEFAULT_PROFILE_PATH) -> str:
    """Return a safe local redirect path after authentication."""
    if not raw_next:
        return fallback
    candidate = raw_next.strip()
    if not candidate:
        return fallback
    if candidate.startswith("/") and "\\" not in candidate:
        return candidate
    return fallback
