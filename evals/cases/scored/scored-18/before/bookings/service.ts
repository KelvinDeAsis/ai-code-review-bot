import { createHold, isHoldExpired, type RoomHold } from "./holds";

export class BookingHoldService {
  private readonly holds = new Map<string, RoomHold>();

  placeHold(id: string, roomId: string, userId: string, ttlSeconds: number): RoomHold {
    const hold = createHold(id, roomId, userId, ttlSeconds);
    this.holds.set(id, hold);
    return hold;
  }

  extendHold(id: string, extraMinutes: number): RoomHold {
    const hold = this.holds.get(id);
    if (!hold) {
      throw new Error(`Hold not found: ${id}`);
    }
    if (isHoldExpired(hold)) {
      this.holds.delete(id);
      throw new Error(`Hold expired: ${id}`);
    }
    if (!Number.isFinite(extraMinutes * 60) || extraMinutes <= 0) {
      throw new Error("extraMinutes must be finite and positive");
    }
    const updated: RoomHold = {
      ...hold,
      expiresAt: hold.expiresAt + extraMinutes * 60,
    };
    this.holds.set(id, updated);
    return updated;
  }

  getActiveHold(id: string): RoomHold | null {
    const hold = this.holds.get(id);
    if (!hold) {
      return null;
    }
    if (isHoldExpired(hold)) {
      this.holds.delete(id);
      return null;
    }
    return hold;
  }
}
