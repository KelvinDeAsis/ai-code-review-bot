import { createHmac, timingSafeEqual } from "crypto";

export function verifyWebhookSignature(
  rawBody: string,
  secret: string,
  signatureHeader: string | undefined
): boolean {
  if (!signatureHeader || !secret) {
    return false;
  }
  const expected = createHmac("sha256", secret)
    .update(rawBody, "utf8")
    .digest("hex");
  const normalized = signatureHeader.trim();
  if (normalized.length !== 64 || /[^0-9a-f]/i.test(normalized)) {
    return false;
  }
  const actualBuf = Buffer.from(normalized, "hex");
  const expectedBuf = Buffer.from(expected, "hex");
  if (actualBuf.length !== expectedBuf.length) {
    return false;
  }
  return timingSafeEqual(actualBuf, expectedBuf);
}
