"use strict";

const ALLOWED_LOCALES = new Set(["en-US", "en-GB", "de-DE", "fr-FR", "ja-JP"]);

function normalizePreferences(prefs) {
  if (!prefs || typeof prefs !== "object" || Array.isArray(prefs)) {
    throw new TypeError("Preferences must be an object");
  }
  const emailDigest = prefs.emailDigest ?? false;
  if (typeof emailDigest !== "boolean") {
    throw new TypeError("emailDigest must be a boolean");
  }
  const rawLocale = prefs.locale ?? "en-US";
  if (typeof rawLocale !== "string") {
    throw new TypeError("locale must be a string");
  }
  const locale = rawLocale.trim() || "en-US";
  if (!ALLOWED_LOCALES.has(locale)) {
    throw new Error(`Unsupported locale: ${locale}`);
  }
  return { emailDigest, locale };
}

async function savePreferences(store, userId, prefs) {
  const normalized = normalizePreferences(prefs);
  await store.putPreferences(userId, normalized);
  return normalized;
}

module.exports = { normalizePreferences, savePreferences };
