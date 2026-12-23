"use strict";

const MS_PER_DAY = 86400000;

function utcDate(year, month, day) {
  const date = new Date(0);
  date.setUTCFullYear(year, month, day);
  return date;
}

function parseIsoDateParts(isoDate) {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(isoDate);
  if (!match) {
    throw new Error(`Invalid ISO date: ${isoDate}`);
  }
  const year = Number(match[1]);
  const month = Number(match[2]) - 1;
  const day = Number(match[3]);
  const check = utcDate(year, month, day);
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
  const startMs = utcDate(start.year, start.month, start.day).getTime();
  const endMs = utcDate(end.year, end.month, end.day).getTime();
  return (endMs - startMs) / MS_PER_DAY;
}

function addUtcDays(isoDate, days) {
  if (!Number.isSafeInteger(days)) {
    throw new Error("days must be a safe integer");
  }
  const parts = parseIsoDateParts(isoDate);
  const target = utcDate(parts.year, parts.month, parts.day + days);
  const year = target.getUTCFullYear();
  if (!Number.isFinite(year) || year < 0 || year > 9999) {
    throw new RangeError("Result is outside the supported calendar range");
  }
  const y = String(year).padStart(4, "0");
  const m = String(target.getUTCMonth() + 1).padStart(2, "0");
  const d = String(target.getUTCDate()).padStart(2, "0");
  return `${y}-${m}-${d}`;
}

module.exports = { parseIsoDateParts, daysBetweenUtc, addUtcDays };
