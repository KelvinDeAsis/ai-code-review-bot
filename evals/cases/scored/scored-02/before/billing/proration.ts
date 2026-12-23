export interface PlanChange {
  oldPeriodCents: number;
  newPeriodCents: number;
  daysRemaining: number;
  totalDays: number;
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
