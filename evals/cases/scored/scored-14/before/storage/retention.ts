export interface StoredFile {
  key: string;
  sizeBytes: number;
  lastModifiedMs: number;
}

const MS_PER_DAY = 86_400_000;

export function selectExpiredFiles(
  entries: readonly StoredFile[],
  maxAgeDays: number,
  nowMs: number,
): StoredFile[] {
  if (maxAgeDays <= 0) {
    throw new Error("maxAgeDays must be positive");
  }
  const cutoffMs = nowMs - maxAgeDays * MS_PER_DAY;
  return entries.filter((entry) => entry.lastModifiedMs < cutoffMs);
}
