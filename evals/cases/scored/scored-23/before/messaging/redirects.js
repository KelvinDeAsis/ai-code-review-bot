const DEFAULT_THREAD_PATH = "/messages/inbox";

function isAllowedThreadPath(value) {
  if (typeof value !== "string") {
    return false;
  }
  return value === DEFAULT_THREAD_PATH || value.startsWith("/messages/");
}

function resolvePostLoginRedirect(nextUrl, fallback = DEFAULT_THREAD_PATH) {
  if (isAllowedThreadPath(nextUrl)) {
    return nextUrl;
  }
  return isAllowedThreadPath(fallback) ? fallback : DEFAULT_THREAD_PATH;
}

module.exports = {
  DEFAULT_THREAD_PATH,
  isAllowedThreadPath,
  resolvePostLoginRedirect,
};
