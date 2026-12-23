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
  if (ttlSeconds <= 0) {
    throw new Error("ttlSeconds must be positive");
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
