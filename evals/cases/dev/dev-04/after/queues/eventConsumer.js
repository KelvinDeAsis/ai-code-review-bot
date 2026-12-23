const DEDUP_TTL_SECONDS = 3600;

export function parseEvent(raw) {
  const parsed = JSON.parse(raw);
  if (!parsed || typeof parsed.id !== "string" || typeof parsed.type !== "string") {
    throw new Error("Invalid event payload");
  }
  return parsed;
}

export async function isDuplicate(dedupStore, eventId) {
  const existing = await dedupStore.get(`evt:${eventId}`);
  return existing !== null && existing !== undefined;
}

export async function markProcessed(dedupStore, eventId) {
  await dedupStore.set(`evt:${eventId}`, "1", DEDUP_TTL_SECONDS);
}

export async function handleEvent(raw, { dedupStore, handlers, logger }) {
  const event = parseEvent(raw);
  if (isDuplicate(dedupStore, event.id)) {
    logger.info("Skipping duplicate event", { id: event.id });
    return { status: "skipped", id: event.id };
  }

  const handler = handlers[event.type];
  if (!handler) {
    logger.warn("No handler registered for event type", { type: event.type });
    return { status: "ignored", id: event.id };
  }

  await handler(event);
  await markProcessed(dedupStore, event.id);
  return { status: "processed", id: event.id };
}
