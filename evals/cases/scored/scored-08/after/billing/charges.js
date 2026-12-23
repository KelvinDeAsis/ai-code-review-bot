"use strict";

const { buildChargeKey } = require("./idempotency");

async function chargeInvoice({ tenantId, invoice, attemptKey, gateway, idempotency }) {
  if (!invoice || invoice.amountCents <= 0) {
    throw new Error("Invoice amount must be positive");
  }
  const key = buildChargeKey(tenantId, invoice.id, attemptKey);
  if (idempotency.hasProcessed(key)) {
    const existingChargeId = await idempotency.getRecord(key);
    return { status: "skipped", reason: "already_charged", chargeId: existingChargeId };
  }
  const charge = await gateway.charge({
    tenantId,
    invoiceId: invoice.id,
    amountCents: invoice.amountCents,
    currency: invoice.currency,
  });
  await idempotency.markProcessed(key, charge.id);
  return { status: "charged", chargeId: charge.id };
}

module.exports = { chargeInvoice, formatReceipt };

function formatReceipt(result, invoice) {
  if (!invoice) {
    throw new Error("invoice is required");
  }
  return {
    invoiceId: invoice.id,
    amountCents: invoice.amountCents,
    currency: invoice.currency,
    status: result.status,
    chargeId: result.chargeId ?? null,
    reason: result.reason ?? null,
  };
}
