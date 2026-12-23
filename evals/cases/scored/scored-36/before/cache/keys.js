"use strict";

function buildCacheKey(namespace, rawKey) {
  const ns = String(namespace);
  if (ns.includes(":")) {
    throw new Error("Cache namespace cannot contain a colon");
  }
  return `${ns}:${rawKey}`;
}

module.exports = { buildCacheKey };
