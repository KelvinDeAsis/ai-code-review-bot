"use strict";

const { buildChargeKey } = require("./idempotency");

async function chargeInvoice({ tenantId, invoice, gateway, idempotency }) {
  if (!invoice || invoice.amountCents <= 0) {
    throw new Error("Invoice amount must be positive");
  }
  const key = buildChargeKey(tenantId, invoice.id);
  const alreadyProcessed = await idempotency.hasProcessed(key);
  if (alreadyProcessed) {
    return { status: "skipped", reason: "already_charged" };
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

module.exports = { chargeInvoice };
