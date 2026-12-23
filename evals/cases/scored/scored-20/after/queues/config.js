const DEFAULT_CONFIG = Object.freeze({
  maxConcurrency: 4,
  timeoutMs: 30000,
});

const CACHE_TTL_MS = 60000;
const MAX_CACHED_QUEUES = 1000;

class QueueConfigLoader {
  constructor(store, nowFn = () => Date.now()) {
    this.store = store;
    this.nowFn = nowFn;
    this.cache = new Map();
  }

  async load(tenantId, queueName) {
    const cacheKey = queueName;
    const now = this.nowFn();
    const cached = this.cache.get(cacheKey);
    if (cached && now < cached.expiresAt) {
      return { ...(await cached.pending) };
    }
    this.cache.delete(cacheKey);
    if (this.cache.size >= MAX_CACHED_QUEUES) {
      this.cache.delete(this.cache.keys().next().value);
    }
    const entry = {
      pending: this.fetchConfig(tenantId, queueName),
      expiresAt: now + CACHE_TTL_MS,
    };
    this.cache.set(cacheKey, entry);
    try {
      return { ...(await entry.pending) };
    } catch (error) {
      if (this.cache.get(cacheKey) === entry) {
        this.cache.delete(cacheKey);
      }
      throw error;
    }
  }

  async fetchConfig(tenantId, queueName) {
    const row = await this.store.getQueueSettings(tenantId, queueName);
    return row
      ? {
          maxConcurrency: row.maxConcurrency ?? DEFAULT_CONFIG.maxConcurrency,
          timeoutMs: row.timeoutMs ?? DEFAULT_CONFIG.timeoutMs,
        }
      : { ...DEFAULT_CONFIG };
  }
}

module.exports = {
  DEFAULT_CONFIG,
  CACHE_TTL_MS,
  QueueConfigLoader,
};
