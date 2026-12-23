"use strict";

function escapeCsvCell(value) {
  if (value === null || value === undefined) {
    return "";
  }
  const text = String(value);
  if (text.includes("\"") || text.includes(",") || text.includes("\n") || text.includes("\r")) {
    return `"${text.replace(/"/g, "\"\"")}"`;
  }
  return text;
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

module.exports = { escapeCsvCell, formatCsv };
