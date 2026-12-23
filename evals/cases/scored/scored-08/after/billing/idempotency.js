"use strict";

function buildChargeKey(tenantId, invoiceId, attemptKey = "default") {
  if (!tenantId || !invoiceId) {
    throw new Error("tenantId and invoiceId are required");
  }
  return `charge:${tenantId}:${invoiceId}:${attemptKey}`;
}

class IdempotencyStore {
  constructor(db) {
    this.db = db;
  }

  async hasProcessed(key) {
    const existing = await this.db.get(key);
    return existing !== null && existing !== undefined;
  }

  async getRecord(key) {
    return this.db.get(key);
  }

  async markProcessed(key, chargeId) {
    await this.db.set(key, chargeId);
  }
}

module.exports = { buildChargeKey, IdempotencyStore };
