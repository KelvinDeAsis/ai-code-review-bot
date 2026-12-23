const DEFAULT_ROUTE = "/dashboard";

function hasControlChars(value: string): boolean {
  for (let i = 0; i < value.length; i += 1) {
    const code = value.charCodeAt(i);
    if (code < 0x20 || code === 0x7f) {
      return true;
    }
  }
  return false;
}

export function isSafeInternalPath(path: string): boolean {
  if (!path || hasControlChars(path)) {
    return false;
  }
  if (!path.startsWith("/") || path.includes("://")) {
    return false;
  }
  return true;
}

export function resolvePostLoginRedirect(
  rawNext: string | undefined,
  fallback = DEFAULT_ROUTE,
): string {
  if (!rawNext) {
    return fallback;
  }
  const trimmed = rawNext.trim();
  if (!isSafeInternalPath(trimmed)) {
    return fallback;
  }
  return trimmed;
}
