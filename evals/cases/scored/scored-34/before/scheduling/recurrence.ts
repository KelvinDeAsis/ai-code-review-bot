import { formatLocalSlot, LocalTimeParts } from "./timezone";

export interface SeriesConfig {
  firstStart: Date;
  occurrences: number;
  intervalDays: number;
  timeZone: string;
}

export function expandDailySeries(config: SeriesConfig): LocalTimeParts[] {
  const { firstStart, occurrences, intervalDays, timeZone } = config;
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
