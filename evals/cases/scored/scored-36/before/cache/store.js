"use strict";

const { buildCacheKey } = require("./keys");

class CacheStore {
  constructor(defaultTtlMs = 60000) {
    this.defaultTtlMs = defaultTtlMs;
    this.entries = new Map();
  }

  get(namespace, key, now = Date.now()) {
    const fullKey = buildCacheKey(namespace, key);
    const entry = this.entries.get(fullKey);
    if (!entry) {
      return undefined;
    }
    if (now >= entry.expiresAt) {
      this.entries.delete(fullKey);
      return undefined;
    }
    return entry.value;
  }

  set(namespace, key, value, ttlMs = this.defaultTtlMs, now = Date.now()) {
    const fullKey = buildCacheKey(namespace, key);
    this.entries.set(fullKey, { value, expiresAt: now + ttlMs });
    return fullKey;
  }

  invalidate(namespace, key) {
    const fullKey = buildCacheKey(namespace, key);
    return this.entries.delete(fullKey);
  }
}

module.exports = { CacheStore };
