const DEFAULT_OPTIONS = Object.freeze({
  maxSize: 10000,
});

function compareJobs(a, b) {
  return a.priority - b.priority || a.enqueuedAt - b.enqueuedAt;
}

class JobPriorityQueue {
  constructor(options = {}) {
    const merged = { ...DEFAULT_OPTIONS, ...options };
    if (!Number.isInteger(merged.maxSize) || merged.maxSize <= 0) {
      throw new RangeError("maxSize must be a positive integer");
    }
    this.maxSize = merged.maxSize;
    this.items = [];
  }

  enqueue(job) {
    if (this.items.length >= this.maxSize) {
      throw new Error("queue capacity reached");
    }
    this.items.push({
      id: job.id,
      priority: Number(job.priority) || 0,
      enqueuedAt: job.enqueuedAt,
    });
  }

  dequeue() {
    if (this.items.length === 0) {
      return null;
    }
    this.items.sort(compareJobs);
    return this.items.shift();
  }

  snapshot() {
    return this.items.slice().sort(compareJobs);
  }

  size() {
    return this.items.length;
  }
}

module.exports = {
  DEFAULT_OPTIONS,
  compareJobs,
  JobPriorityQueue,
};
