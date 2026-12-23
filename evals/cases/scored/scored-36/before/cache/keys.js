"use strict";

function buildCacheKey(namespace, rawKey) {
  return `${namespace}:${rawKey}`;
}

module.exports = { buildCacheKey };
