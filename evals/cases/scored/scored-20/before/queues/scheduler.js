const { loadQueueConfig } = require("./config");

class JobScheduler {
  constructor(store, activeCounts) {
    this.store = store;
    this.activeCounts = activeCounts;
  }

  async canDispatch(tenantId, queueName) {
    const config = await loadQueueConfig(this.store, tenantId, queueName);
    const key = `${tenantId}:${queueName}`;
    const running = this.activeCounts.get(key) || 0;
    return running < config.maxConcurrency;
  }
}

module.exports = { JobScheduler };
