"use strict";

const MS_PER_DAY = 86400000;

function parseIsoDateParts(isoDate) {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(isoDate);
  if (!match) {
    throw new Error(`Invalid ISO date: ${isoDate}`);
  }
  const year = Number(match[1]);
  const month = Number(match[2]) - 1;
  const day = Number(match[3]);
  const check = new Date(Date.UTC(year, month, day));
  if (
    check.getUTCFullYear() !== year ||
    check.getUTCMonth() !== month ||
    check.getUTCDate() !== day
  ) {
    throw new Error(`Calendar date does not exist: ${isoDate}`);
  }
  return { year, month, day };
}

function daysBetweenUtc(startIso, endIso) {
  const start = parseIsoDateParts(startIso);
  const end = parseIsoDateParts(endIso);
  const startMs = Date.UTC(start.year, start.month, start.day);
  const endMs = Date.UTC(end.year, end.month, end.day);
  return (endMs - startMs) / MS_PER_DAY;
}

function addUtcDays(isoDate, days) {
  if (!Number.isInteger(days)) {
    throw new Error("days must be an integer");
  }
  const parts = parseIsoDateParts(isoDate);
  const target = new Date(Date.UTC(parts.year, parts.month, parts.day + days));
  const y = String(target.getUTCFullYear()).padStart(4, "0");
  const m = String(target.getUTCMonth() + 1).padStart(2, "0");
  const d = String(target.getUTCDate()).padStart(2, "0");
  return `${y}-${m}-${d}`;
}

module.exports = { parseIsoDateParts, daysBetweenUtc, addUtcDays };
