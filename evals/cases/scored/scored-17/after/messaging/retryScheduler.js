const { computeRetryDelay } = require("./backoff");

class RetryScheduler {
  constructor(enqueueFn, nowFn = () => Date.now(), { maxEntries = 5000 } = {}) {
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
      throw new Error("retry scheduler capacity reached");
    }
    const delayMs = computeRetryDelay(attempt, jitterRatio);
    const runAt = this.nowFn() + delayMs;
    this.scheduled.set(messageId, runAt);
    try {
      this.enqueueFn({ messageId, attempt, runAt });
    } catch (error) {
      this.scheduled.delete(messageId);
      throw error;
    }
    return runAt;
  }

  clear(messageId) {
    this.scheduled.delete(messageId);
  }
}

module.exports = { RetryScheduler };
