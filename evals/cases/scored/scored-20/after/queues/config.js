const DEFAULT_CONFIG = Object.freeze({
  maxConcurrency: 4,
  timeoutMs: 30000,
});

const CACHE_TTL_MS = 60000;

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
      return { ...cached.config };
    }
    const row = await this.store.getQueueSettings(tenantId, queueName);
    const config = row
      ? {
          maxConcurrency: row.maxConcurrency ?? DEFAULT_CONFIG.maxConcurrency,
          timeoutMs: row.timeoutMs ?? DEFAULT_CONFIG.timeoutMs,
        }
      : { ...DEFAULT_CONFIG };
    this.cache.set(cacheKey, { config, expiresAt: now + CACHE_TTL_MS });
    return { ...config };
  }

  invalidate(queueName) {
    this.cache.delete(queueName);
  }
}

module.exports = {
  DEFAULT_CONFIG,
  CACHE_TTL_MS,
  QueueConfigLoader,
};
