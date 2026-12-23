import { buildProrationBreakdown, type PlanChange } from "./proration";

export interface InvoiceLine {
  description: string;
  amountCents: number;
}

export interface InvoiceSummary {
  lines: InvoiceLine[];
  subtotalCents: number;
  taxCents: number;
  totalCents: number;
}

export function summarizeInvoice(
  lines: readonly InvoiceLine[],
  region: string,
  taxRates: Record<string, number>,
  planChange?: PlanChange,
): InvoiceSummary {
  if (!Object.prototype.hasOwnProperty.call(taxRates, region)) {
    throw new Error(`Unknown tax region: ${region}`);
  }
  const items: InvoiceLine[] = [...lines];
  if (planChange) {
    const breakdown = buildProrationBreakdown(planChange);
    if (breakdown.creditCents !== 0) {
      items.push({ description: "Plan downgrade credit", amountCents: breakdown.creditCents });
    }
    if (breakdown.chargeCents !== 0) {
      items.push({ description: "Plan upgrade proration", amountCents: breakdown.chargeCents });
    }
  }
  items.sort((a, b) => b.amountCents - a.amountCents);
  const subtotalCents = items.reduce((sum, line) => sum + line.amountCents, 0);
  const taxCents = subtotalCents > 0 ? Math.trunc(subtotalCents * taxRates[region]) : 0;
  return {
    lines: items,
    subtotalCents,
    taxCents,
    totalCents: subtotalCents + taxCents,
  };
}
