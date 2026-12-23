const BASE_DELAY_MS = 500;
const MAX_SHIFT = 6;
const MAX_DELAY_MS = BASE_DELAY_MS * (1 << MAX_SHIFT);

function computeRetryDelay(attempt, jitterRatio = 0) {
  const safeAttempt = Math.max(0, Math.floor(Number(attempt) || 0));
  const multiplier = 1 << Math.min(safeAttempt, MAX_SHIFT);
  const rawDelay = Math.min(BASE_DELAY_MS * multiplier, MAX_DELAY_MS);
  const boundedJitter = Math.max(0, Math.min(1, jitterRatio));
  return Math.round(rawDelay * (1 + boundedJitter * 0.1));
}

module.exports = {
  BASE_DELAY_MS,
  MAX_SHIFT,
  MAX_DELAY_MS,
  computeRetryDelay,
};
