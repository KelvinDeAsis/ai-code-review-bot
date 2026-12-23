"use strict";

function normalizeSegment(value) {
  return String(value).trim().toLowerCase();
}

function buildCacheKey(namespace, rawKey) {
  const ns = normalizeSegment(namespace);
  const key = normalizeSegment(rawKey);
  if (!ns || !key) {
    throw new Error("Cache namespace and key must be non-empty");
  }
  return `${ns}:${key}`;
}

module.exports = { normalizeSegment, buildCacheKey };
