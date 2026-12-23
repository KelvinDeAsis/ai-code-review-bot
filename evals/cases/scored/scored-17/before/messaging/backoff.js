const DEFAULT_DELAY_MS = 1000;

function computeRetryDelay(attempt) {
  if (attempt <= 0) {
    return DEFAULT_DELAY_MS;
  }
  return DEFAULT_DELAY_MS * Math.min(attempt + 1, 10);
}

module.exports = {
  DEFAULT_DELAY_MS,
  computeRetryDelay,
};
