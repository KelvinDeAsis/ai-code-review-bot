const DEFAULT_THREAD_PATH = "/messages/inbox";
const CONTROL_CHAR_RE = /[\u0000-\u001f\u007f]/;

function sanitizeRedirectCandidate(value) {
  if (typeof value !== "string") {
    return "";
  }
  return value.trim();
}

function isSafeRelativePath(value) {
  return (
    typeof value === "string" &&
    value.startsWith("/") &&
    !value.includes("\\") &&
    !CONTROL_CHAR_RE.test(value)
  );
}

function resolvePostLoginRedirect(nextUrl, fallback = DEFAULT_THREAD_PATH) {
  const candidate = sanitizeRedirectCandidate(nextUrl);
  if (isSafeRelativePath(candidate)) {
    return candidate;
  }
  const fallbackPath = sanitizeRedirectCandidate(fallback);
  return isSafeRelativePath(fallbackPath) ? fallbackPath : DEFAULT_THREAD_PATH;
}

function buildLoginRedirectUrl(nextUrl, fallback = DEFAULT_THREAD_PATH) {
  const safeNext = resolvePostLoginRedirect(nextUrl, fallback);
  const params = new URLSearchParams({ next: safeNext });
  return `/login?${params}`;
}

module.exports = {
  DEFAULT_THREAD_PATH,
  isSafeRelativePath,
  resolvePostLoginRedirect,
  buildLoginRedirectUrl,
};
