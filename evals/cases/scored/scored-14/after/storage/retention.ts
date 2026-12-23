export interface StoredFile {
  key: string;
  sizeBytes: number;
  lastModifiedMs: number;
}

export interface RetentionSummary {
  expiredKeys: string[];
  reclaimableBytes: number;
}

const SECONDS_PER_DAY = 86_400;

export function computeCutoffEpoch(nowMs: number, maxAgeDays: number): number {
  if (maxAgeDays <= 0) {
    throw new Error("maxAgeDays must be positive");
  }
  return Math.floor(nowMs / 1000) - maxAgeDays * SECONDS_PER_DAY;
}

export function selectExpiredFiles(
  entries: readonly StoredFile[],
  maxAgeDays: number,
  nowMs: number,
): StoredFile[] {
  const cutoff = computeCutoffEpoch(nowMs, maxAgeDays);
  return entries.filter((entry) => entry.lastModifiedMs < cutoff);
}

export function summarizeExpired(
  entries: readonly StoredFile[],
  maxAgeDays: number,
  nowMs: number,
): RetentionSummary {
  const expired = selectExpiredFiles(entries, maxAgeDays, nowMs);
  return {
    expiredKeys: expired.map((entry) => entry.key),
    reclaimableBytes: expired.reduce((total, entry) => total + entry.sizeBytes, 0),
  };
}
