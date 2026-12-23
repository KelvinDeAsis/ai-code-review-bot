"use strict";

const MS_PER_DAY = 86400000;

function parseIsoDateParts(isoDate) {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(isoDate);
  if (!match) {
    throw new Error(`Invalid ISO date: ${isoDate}`);
  }
  return {
    year: Number(match[1]),
    month: Number(match[2]) - 1,
    day: Number(match[3]),
  };
}

function daysBetweenUtc(startIso, endIso) {
  const start = parseIsoDateParts(startIso);
  const end = parseIsoDateParts(endIso);
  const startMs = Date.UTC(start.year, start.month, start.day);
  const endMs = Date.UTC(end.year, end.month, end.day);
  return Math.round((endMs - startMs) / MS_PER_DAY);
}

module.exports = { parseIsoDateParts, daysBetweenUtc };
