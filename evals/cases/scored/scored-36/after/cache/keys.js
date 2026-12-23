"use strict";

function normalizeSegment(value) {
  return String(value ?? "").trim().toLowerCase();
}

function joinCacheKey(namespace, key) {
  if (!namespace || !key) {
    throw new Error("Cache namespace and key must be non-empty");
  }
  if (namespace.includes(":")) {
    throw new Error("Cache namespace cannot contain a colon");
  }
  return `${namespace}:${key}`;
}

function buildCacheKey(namespace, rawKey) {
  return joinCacheKey(normalizeSegment(namespace), normalizeSegment(rawKey));
}

module.exports = { normalizeSegment, buildCacheKey, joinCacheKey };
