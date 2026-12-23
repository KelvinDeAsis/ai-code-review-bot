import { formatLocalSlot, type LocalTimeParts } from "./timezone";

export interface SeriesConfig {
  firstStart: Date;
  occurrences: number;
  intervalDays: number;
  timeZone: string;
}

export function expandDailySeries(config: SeriesConfig): LocalTimeParts[] {
  const { firstStart, occurrences, intervalDays, timeZone } = config;
  if (timeZone !== "UTC") {
    throw new Error("Recurring appointments are only supported in UTC");
  }
  if (!Number.isSafeInteger(occurrences) || !Number.isSafeInteger(intervalDays)) {
    throw new Error("Occurrence count and interval must be safe integers");
  }
  if (occurrences <= 0 || intervalDays <= 0) {
    return [];
  }
  const results: LocalTimeParts[] = [];
  for (let i = 0; i < occurrences; i += 1) {
    const next = new Date(firstStart.getTime());
    next.setUTCDate(next.getUTCDate() + i * intervalDays);
    results.push(formatLocalSlot(next, timeZone));
  }
  return results;
}
