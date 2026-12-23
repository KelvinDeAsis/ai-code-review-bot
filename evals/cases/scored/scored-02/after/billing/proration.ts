export interface PlanChange {
  oldPeriodCents: number;
  newPeriodCents: number;
  daysRemaining: number;
  totalDays: number;
}

export interface ProrationBreakdown {
  creditCents: number;
  chargeCents: number;
  netCents: number;
}

export function calculateProrationCents(change: PlanChange): number {
  if (!Number.isFinite(change.totalDays) || change.totalDays <= 0) {
    throw new Error("totalDays must be positive");
  }
  if (!Number.isFinite(change.daysRemaining) || change.daysRemaining < 0 || change.daysRemaining > change.totalDays) {
    throw new Error("daysRemaining must be within billing period");
  }
  const delta = change.newPeriodCents - change.oldPeriodCents;
  if (delta === 0 || change.daysRemaining === 0) {
    return 0;
  }
  return Math.trunc((delta * change.daysRemaining) / change.totalDays);
}

export function buildProrationBreakdown(change: PlanChange): ProrationBreakdown {
  const netCents = calculateProrationCents(change);
  if (!Number.isFinite(netCents)) {
    throw new Error("Proration amount must be finite");
  }
  if (netCents < 0) {
    return { creditCents: netCents, chargeCents: 0, netCents };
  }
  return { creditCents: 0, chargeCents: netCents, netCents };
}
