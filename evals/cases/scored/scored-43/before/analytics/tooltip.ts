export interface MetricTooltip {
  label: string;
  formattedValue: string;
}

export function escapeHtml(raw: string): string {
  return raw
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

export function renderMetricTooltip(metric: MetricTooltip): string {
  const label = escapeHtml(metric.label);
  const value = escapeHtml(metric.formattedValue);
  return `<div class="tooltip"><strong>${label}</strong>: <span>${value}</span></div>`;
}
