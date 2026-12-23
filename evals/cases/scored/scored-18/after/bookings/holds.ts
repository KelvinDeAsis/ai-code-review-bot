export interface RoomHold {
  id: string;
  roomId: string;
  userId: string;
  expiresAt: number;
}

export function createHold(
  id: string,
  roomId: string,
  userId: string,
  ttlSeconds: number,
  nowMs: number = Date.now()
): RoomHold {
  if (!Number.isFinite(ttlSeconds * 1000) || ttlSeconds <= 0) {
    throw new Error("ttlSeconds must be finite and positive");
  }
  return {
    id,
    roomId,
    userId,
    expiresAt: nowMs + ttlSeconds * 1000,
  };
}

export function isHoldExpired(
  hold: RoomHold,
  nowMs: number = Date.now()
): boolean {
  return nowMs >= hold.expiresAt;
}
