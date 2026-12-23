import { HOLD_TTL_SECONDS } from "../config/ttl.js";

export function isHoldActive(hold, now = Date.now()) {
  if (!hold) {
    return false;
  }
  return hold.expiresAt > now;
}

export function createSeatHold(store, seatId, userId, now = Date.now()) {
  const existing = store.get(seatId);
  if (isHoldActive(existing, now)) {
    throw new Error(`Seat ${seatId} is already held`);
  }
  const hold = {
    seatId,
    userId,
    createdAt: now,
    expiresAt: now + HOLD_TTL_SECONDS,
  };
  store.set(seatId, hold);
  return hold;
}

export function pruneExpiredHolds(store, now = Date.now()) {
  let removed = 0;
  for (const [seatId, hold] of store.entries()) {
    if (!isHoldActive(hold, now)) {
      store.delete(seatId);
      removed += 1;
    }
  }
  return removed;
}
