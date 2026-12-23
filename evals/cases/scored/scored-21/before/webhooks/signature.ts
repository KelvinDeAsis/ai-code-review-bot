import crypto from "crypto";

export function verifyWebhookSignature(
  rawBody: string,
  secret: string,
  signatureHeader: string | undefined
): boolean {
  if (!signatureHeader || !secret) {
    return false;
  }
  const expected = crypto
    .createHmac("sha256", secret)
    .update(rawBody, "utf8")
    .digest("hex");
  const actualBuf = Buffer.from(signatureHeader.trim(), "hex");
  const expectedBuf = Buffer.from(expected, "hex");
  if (actualBuf.length !== expectedBuf.length) {
    return false;
  }
  return crypto.timingSafeEqual(actualBuf, expectedBuf);
}
