export interface BucketConfig {
  capacity: number;
  refillPerSec: number;
}

export interface BucketState {
  tokens: number;
  lastRefillMs: number;
}

export function shardIndexForKey(key: string, shardCount: number): number {
  if (!Number.isInteger(shardCount) || shardCount <= 0) {
    throw new RangeError("shardCount must be a positive integer");
  }
  let hash = 2166136261;
  for (let i = 0; i < key.length; i += 1) {
    hash ^= key.charCodeAt(i);
    hash = Math.imul(hash, 16777619);
  }
  return (hash >>> 0) % shardCount;
}

export function consumeToken(
  buckets: Map<string, BucketState>,
  key: string | null | undefined,
  config: BucketConfig,
  nowMs: number = Date.now(),
): boolean {
  if (key == null || key.length === 0) {
    return false;
  }
  const existing = buckets.get(key);
  let tokens: number;
  if (!existing) {
    tokens = config.capacity;
  } else {
    const elapsedSec = Math.max(0, (nowMs - existing.lastRefillMs) / 1000);
    tokens = Math.min(config.capacity, existing.tokens + elapsedSec * config.refillPerSec);
  }

  if (tokens < 1) {
    buckets.set(key, { tokens, lastRefillMs: nowMs });
    return false;
  }
  buckets.set(key, { tokens: tokens - 1, lastRefillMs: nowMs });
  return true;
}
