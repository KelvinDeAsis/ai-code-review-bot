export interface TimeSlot {
  id: string;
  startMinutes: number;
  endMinutes: number;
}

export interface CalendarDay {
  year: number;
  month: number;
  day: number;
}

export function isValidSlot(slot: TimeSlot): boolean {
  return (
    slot.startMinutes >= 0 &&
    slot.endMinutes <= 1440 &&
    slot.startMinutes < slot.endMinutes
  );
}

/**
 * Returns the number of days in a 1-based calendar month (1 = January, 12 = December).
 */
export function daysInMonth(year: number, month: number): number {
  if (!Number.isInteger(month) || month < 1 || month > 12) {
    throw new RangeError(`Invalid month: ${month}`);
  }
  if (!Number.isInteger(year) || year < 1) {
    throw new RangeError(`Invalid year: ${year}`);
  }
  return new Date(year, month, 0).getDate();
}

export function buildMonthDays(year: number, month: number): CalendarDay[] {
  const total = daysInMonth(year, month);
  const days: CalendarDay[] = [];
  for (let day = 1; day <= total; day += 1) {
    days.push({ year, month, day });
  }
  return days;
}

export function sortSlotsByStart(slots: readonly TimeSlot[]): TimeSlot[] {
  return [...slots].sort((a, b) => a.startMinutes - b.startMinutes);
}

export function findOverlappingPairs(
  slots: readonly TimeSlot[],
): Array<[TimeSlot, TimeSlot]> {
  const ordered = sortSlotsByStart(slots.filter(isValidSlot));
  const overlaps: Array<[TimeSlot, TimeSlot]> = [];
  for (let i = 0; i < ordered.length; i += 1) {
    for (let j = i + 1; j < ordered.length; j += 1) {
      if (ordered[j].startMinutes < ordered[i].endMinutes) {
        overlaps.push([ordered[i], ordered[j]]);
      } else {
        break;
      }
    }
  }
  return overlaps;
}
