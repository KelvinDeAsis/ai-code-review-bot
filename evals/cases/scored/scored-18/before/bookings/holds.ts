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
  nowSeconds: number = Math.floor(Date.now() / 1000)
): RoomHold {
  if (!Number.isFinite(ttlSeconds) || ttlSeconds <= 0) {
    throw new Error("ttlSeconds must be finite and positive");
  }
  return {
    id,
    roomId,
    userId,
    expiresAt: nowSeconds + ttlSeconds,
  };
}

export function isHoldExpired(
  hold: RoomHold,
  nowSeconds: number = Math.floor(Date.now() / 1000)
): boolean {
  return nowSeconds >= hold.expiresAt;
}
