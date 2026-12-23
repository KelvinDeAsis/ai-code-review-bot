import { formatLocalSlot, isValidTimeZone, type LocalTimeParts } from "./timezone";

export interface SeriesConfig {
  firstStart: Date;
  occurrences: number;
  intervalDays: number;
  timeZone: string;
}

const MS_PER_DAY = 24 * 60 * 60 * 1000;

export function expandDailySeries(config: SeriesConfig): LocalTimeParts[] {
  const { firstStart, occurrences, intervalDays, timeZone } = config;
  if (!isValidTimeZone(timeZone)) {
    throw new Error(`Unknown time zone: ${timeZone}`);
  }
  if (!Number.isSafeInteger(occurrences) || !Number.isSafeInteger(intervalDays)) {
    throw new Error("Occurrence count and interval must be safe integers");
  }
  if (occurrences <= 0 || intervalDays <= 0) {
    return [];
  }
  const startMs = firstStart.getTime();
  const stepMs = intervalDays * MS_PER_DAY;
  const results: LocalTimeParts[] = [];
  for (let i = 0; i < occurrences; i += 1) {
    const next = new Date(startMs + i * stepMs);
    results.push(formatLocalSlot(next, timeZone));
  }
  return results;
}

export function expandWeeklySeries(
  firstStart: Date,
  weeks: number,
  timeZone: string,
): LocalTimeParts[] {
  return expandDailySeries({
    firstStart,
    occurrences: weeks,
    intervalDays: 7,
    timeZone,
  });
}
