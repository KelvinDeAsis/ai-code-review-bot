"use strict";

const FORMULA_PREFIX = /^[=+\-@\t\r]/;

function escapeCsvCell(value) {
  if (value === null || value === undefined) {
    return "";
  }
  let text = String(value);
  if (FORMULA_PREFIX.test(text)) {
    text = `'${text}`;
  }
  if (text.includes("\"") || text.includes(",") || text.includes("\n") || text.includes("\r")) {
    return `"${text.replace(/"/g, "\"\"")}"`;
  }
  return text;
}

function aggregateByGroup(rows, groupKey, valueKey) {
  const totals = Object.create(null);
  for (const row of rows) {
    const group = String(row[groupKey] ?? "unknown");
    const amount = Number(row[valueKey] ?? 0);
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
    lines.push(columns.map((col) => escapeCsvCell(row[col])).join(","));
  }
  return lines.join("\n");
}

module.exports = { escapeCsvCell, aggregateByGroup, formatCsv };
