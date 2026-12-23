export interface LocalTimeParts {
  date: string;
  time: string;
  timeZone: string;
}

export function formatLocalSlot(instant: Date, timeZone: string): LocalTimeParts {
  const formatter = new Intl.DateTimeFormat("en-CA", {
    timeZone,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  });
  const parts = formatter.formatToParts(instant);
  const lookup = (type: Intl.DateTimeFormatPartTypes): string =>
    parts.find((part) => part.type === type)?.value ?? "";
  return {
    date: `${lookup("year")}-${lookup("month")}-${lookup("day")}`,
    time: `${lookup("hour")}:${lookup("minute")}`,
    timeZone,
  };
}
