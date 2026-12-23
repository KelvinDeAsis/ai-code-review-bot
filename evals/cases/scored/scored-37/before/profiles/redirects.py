"""Post-login and profile-update redirect helpers."""

DEFAULT_PROFILE_PATH = "/profile"


def resolve_post_login_redirect(raw_next: str | None) -> str:
    """Return a safe local redirect path after authentication."""
    if not raw_next:
        return DEFAULT_PROFILE_PATH
    candidate = raw_next.strip()
    if candidate == "/":
        return candidate
    if candidate.startswith("/profile") or candidate.startswith("/settings"):
        return candidate
    return DEFAULT_PROFILE_PATH
