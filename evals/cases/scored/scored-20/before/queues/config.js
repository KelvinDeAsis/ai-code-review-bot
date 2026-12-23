const DEFAULT_CONFIG = Object.freeze({
  maxConcurrency: 4,
  timeoutMs: 30000,
});

async function loadQueueConfig(store, tenantId, queueName) {
  const row = await store.getQueueSettings(tenantId, queueName);
  if (!row) {
    return { ...DEFAULT_CONFIG };
  }
  return {
    maxConcurrency: row.maxConcurrency ?? DEFAULT_CONFIG.maxConcurrency,
    timeoutMs: row.timeoutMs ?? DEFAULT_CONFIG.timeoutMs,
  };
}

module.exports = {
  DEFAULT_CONFIG,
  loadQueueConfig,
};
