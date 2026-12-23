export interface BucketConfig {
  capacity: number;
  refillPerSec: number;
}

export interface BucketState {
  tokens: number;
  lastRefillMs: number;
}
