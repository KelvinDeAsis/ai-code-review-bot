export function parseEvent(raw) {
  const parsed = JSON.parse(raw);
  if (!parsed || typeof parsed.id !== "string" || typeof parsed.type !== "string") {
    throw new Error("Invalid event payload");
  }
  return parsed;
}
