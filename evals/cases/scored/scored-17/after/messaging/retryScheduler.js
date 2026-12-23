const { computeRetryDelay } = require("./backoff");

class RetryScheduler {
  constructor(enqueueFn, { maxEntries = 5000, nowFn = () => Date.now() } = {}) {
    if (!Number.isInteger(maxEntries) || maxEntries <= 0) {
      throw new RangeError("maxEntries must be a positive integer");
    }
    this.enqueueFn = enqueueFn;
    this.maxEntries = maxEntries;
    this.nowFn = nowFn;
    this.scheduled = new Map();
  }

  schedule(messageId, attempt, jitterRatio = 0) {
    if (this.scheduled.has(messageId)) {
      return null;
    }
    if (this.scheduled.size >= this.maxEntries) {
      const oldestKey = this.scheduled.keys().next().value;
      if (oldestKey !== undefined) {
        this.scheduled.delete(oldestKey);
      }
    }
    const delayMs = computeRetryDelay(attempt, jitterRatio);
    const runAt = this.nowFn() + delayMs;
    this.scheduled.set(messageId, runAt);
    this.enqueueFn({ messageId, attempt, runAt });
    return runAt;
  }

  clear(messageId) {
    this.scheduled.delete(messageId);
  }
}

module.exports = { RetryScheduler };
