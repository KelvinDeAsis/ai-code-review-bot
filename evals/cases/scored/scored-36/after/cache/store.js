"use strict";

const { buildCacheKey, joinCacheKey } = require("./keys");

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
    const fullKey = joinCacheKey(String(namespace ?? "").trim(), String(key ?? "").trim());
    return this.entries.delete(fullKey);
  }

  purgeExpired(now = Date.now()) {
    let removed = 0;
    for (const [fullKey, entry] of this.entries.entries()) {
      if (now >= entry.expiresAt) {
        this.entries.delete(fullKey);
        removed += 1;
      }
    }
    return removed;
  }
}

module.exports = { CacheStore };
