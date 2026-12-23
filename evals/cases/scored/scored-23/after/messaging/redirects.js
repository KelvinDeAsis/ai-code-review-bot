const DEFAULT_THREAD_PATH = "/messages/inbox";
const CONTROL_CHAR_RE = /[\u0000-\u001f\u007f]/;

function sanitizeRedirectCandidate(value) {
  if (typeof value !== "string") {
    return "";
  }
  const trimmed = value.trim();
  if (!trimmed || CONTROL_CHAR_RE.test(trimmed)) {
    return "";
  }
  return trimmed;
}

function isSafeRelativePath(value) {
  return value.startsWith("/") && !value.includes("\\");
}

function resolvePostLoginRedirect(nextUrl, fallback = DEFAULT_THREAD_PATH) {
  const candidate = sanitizeRedirectCandidate(nextUrl);
  if (isSafeRelativePath(candidate)) {
    return candidate;
  }
  return fallback;
}

function buildLoginRedirectUrl(nextUrl, fallback = DEFAULT_THREAD_PATH) {
  const safeNext = resolvePostLoginRedirect(nextUrl, fallback);
  return `/login?next=${encodeURIComponent(safeNext)}`;
}

module.exports = {
  DEFAULT_THREAD_PATH,
  isSafeRelativePath,
  resolvePostLoginRedirect,
  buildLoginRedirectUrl,
};
