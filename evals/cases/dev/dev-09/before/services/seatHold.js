export function isHoldActive(hold, now = Date.now()) {
  if (!hold) {
    return false;
  }
  return hold.expiresAt > now;
}
