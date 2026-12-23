class JobPriorityQueue {
  constructor() {
    this.items = [];
  }

  enqueue(job) {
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
    return this.items.shift();
  }

  size() {
    return this.items.length;
  }
}

module.exports = { JobPriorityQueue };
