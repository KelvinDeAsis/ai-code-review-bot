export interface Notice {
  level: "info" | "warning" | "error";
  title: string;
  message: string;
  linkText?: string;
  linkUrl?: string;
}

const VALID_LEVELS = new Set(["info", "warning", "error"]);

export function escapeHtml(value: string): string {
  return value
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function isSafeUrl(url: string): boolean {
  return url.startsWith("https://");
}

export function renderStatusBanner(notice: Notice): string {
  const level = VALID_LEVELS.has(notice.level) ? notice.level : "info";
  const safeTitle = escapeHtml(notice.title);
  let linkMarkup = "";
  if (notice.linkText && notice.linkUrl && isSafeUrl(notice.linkUrl)) {
    linkMarkup = ` <a href="${escapeHtml(notice.linkUrl)}">${escapeHtml(notice.linkText)}</a>`;
  }
  return [
    `<div class="banner banner-${level}">`,
    `  <strong>${safeTitle}</strong>`,
    `  <p class="banner-body">${notice.message}</p>${linkMarkup}`,
    `</div>`,
  ].join("\n");
}
