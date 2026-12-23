import { isTimestampFresh, verifyWebhookSignature } from "./signature";

export interface WebhookRequest {
  rawBody: string;
  headers: Record<string, string | undefined>;
}

export interface WebhookResponse {
  status: number;
  body: string;
}

export async function handleWebhook(
  req: WebhookRequest,
  secret: string,
  processEvent: (payload: unknown) => Promise<void>
): Promise<WebhookResponse> {
  const timestamp = req.headers["x-webhook-timestamp"];
  if (!isTimestampFresh(timestamp)) {
    return { status: 401, body: "stale timestamp" };
  }
  const signature = req.headers["x-webhook-signature"];
  if (!verifyWebhookSignature(req.rawBody, timestamp, secret, signature)) {
    return { status: 401, body: "invalid signature" };
  }
  let payload: unknown;
  try {
    payload = JSON.parse(req.rawBody);
  } catch {
    return { status: 400, body: "invalid json" };
  }
  await processEvent(payload);
  return { status: 200, body: "ok" };
}
