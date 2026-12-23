export interface TimeSlot {
  id: string;
  startMinutes: number;
  endMinutes: number;
}

export function isValidSlot(slot: TimeSlot): boolean {
  return (
    slot.startMinutes >= 0 &&
    slot.endMinutes <= 1440 &&
    slot.startMinutes < slot.endMinutes
  );
}
