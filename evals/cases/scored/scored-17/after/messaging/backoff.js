const BASE_DELAY_MS = 500;
const MAX_SHIFT = 6;
const MAX_DELAY_MS = BASE_DELAY_MS * (1 << MAX_SHIFT);

function computeRetryDelay(attempt, jitterRatio = 0) {
  const safeAttempt = Math.max(0, Math.floor(Number(attempt) || 0));
  const multiplier = 1 << Math.min(safeAttempt, MAX_SHIFT);
  const rawDelay = BASE_DELAY_MS * multiplier;
  const boundedJitter = Math.max(0, Math.min(1, Number(jitterRatio) || 0));
  return Math.min(MAX_DELAY_MS, Math.round(rawDelay * (1 + boundedJitter * 0.1)));
}

module.exports = {
  BASE_DELAY_MS,
  MAX_SHIFT,
  MAX_DELAY_MS,
  computeRetryDelay,
};
