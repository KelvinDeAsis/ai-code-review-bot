const ALLOWED_PREFIXES = ["/dashboard", "/settings", "/billing", "/reports"];

export function isAllowedRoute(path: string): boolean {
  return ALLOWED_PREFIXES.some(
    (prefix) => path === prefix || path.startsWith(`${prefix}/`),
  );
}

export function resolvePostLoginRedirect(
  rawNext: string | undefined,
  fallback = "/dashboard",
): string {
  if (!rawNext) {
    return fallback;
  }
  const trimmed = rawNext.trim();
  if (!trimmed || !isAllowedRoute(trimmed)) {
    return fallback;
  }
  return trimmed;
}
