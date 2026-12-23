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
): InvoiceSummary {
  if (!Object.prototype.hasOwnProperty.call(taxRates, region)) {
    throw new Error(`Unknown tax region: ${region}`);
  }
  const subtotalCents = lines.reduce((sum, line) => sum + line.amountCents, 0);
  const taxCents = subtotalCents > 0 ? Math.trunc(subtotalCents * taxRates[region]) : 0;
  return {
    lines: [...lines],
    subtotalCents,
    taxCents,
    totalCents: subtotalCents + taxCents,
  };
}
