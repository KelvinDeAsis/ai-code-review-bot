"use strict";

const FORMULA_PREFIX = /^(?:\s*[=+\-@＝＋－＠]|[\t\r\n])/u;

function escapeCsvCell(value) {
  if (value === null || value === undefined) {
    return "";
  }
  let text = String(value);
  if (typeof value !== "number" && FORMULA_PREFIX.test(text)) {
    text = `Text: ${text}`;
  }
  if (/[",;\t\r\n]/.test(text)) {
    return `"${text.replace(/"/g, "\"\"")}"`;
  }
  return text;
}

function aggregateByGroup(rows, groupKey, valueKey) {
  const totals = Object.create(null);
  for (const row of rows) {
    const groupValue = Object.hasOwn(row, groupKey) ? row[groupKey] : null;
    const amountValue = Object.hasOwn(row, valueKey) ? row[valueKey] : null;
    const group = String(groupValue ?? "unknown");
    const amount = Number(amountValue ?? 0);
    if (!Number.isFinite(amount)) {
      continue;
    }
    totals[group] = (totals[group] ?? 0) + amount;
  }
  return Object.entries(totals).map(([group, total]) => ({ group, total }));
}

function formatCsv(columns, rows) {
  if (!Array.isArray(columns) || columns.length === 0) {
    return "";
  }
  const lines = [columns.map(escapeCsvCell).join(",")];
  for (const row of rows) {
    lines.push(columns.map((col) => escapeCsvCell(Object.hasOwn(row, col) ? row[col] : null)).join(","));
  }
  return lines.join("\n");
}

module.exports = { escapeCsvCell, aggregateByGroup, formatCsv };
