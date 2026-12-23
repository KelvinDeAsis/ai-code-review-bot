const { QueueConfigLoader } = require("./config");

class JobScheduler {
  constructor(store, activeCounts, nowFn = () => Date.now()) {
    this.configLoader = new QueueConfigLoader(store, nowFn);
    this.activeCounts = activeCounts;
  }

  async canDispatch(tenantId, queueName) {
    const config = await this.configLoader.load(tenantId, queueName);
    const key = `${tenantId}:${queueName}`;
    const running = this.activeCounts.get(key) || 0;
    return running < config.maxConcurrency;
  }

  async getTimeoutMs(tenantId, queueName) {
    const config = await this.configLoader.load(tenantId, queueName);
    return config.timeoutMs;
  }
}

module.exports = { JobScheduler };
