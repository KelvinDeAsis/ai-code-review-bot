const { computeRetryDelay } = require("./backoff");

class RetryScheduler {
  constructor(enqueueFn, nowFn = () => Date.now()) {
    this.enqueueFn = enqueueFn;
    this.nowFn = nowFn;
    this.scheduled = new Map();
  }

  schedule(messageId, attempt) {
    if (this.scheduled.has(messageId)) {
      return null;
    }
    const delayMs = computeRetryDelay(attempt);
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
