"use strict";

const ALLOWED_LOCALES = new Set(["en-US", "en-GB", "de-DE", "fr-FR", "ja-JP"]);

function normalizePreferences(prefs) {
  const rawLocale = typeof prefs.locale === "string" ? prefs.locale.trim() : "en-US";
  if (!ALLOWED_LOCALES.has(rawLocale)) {
    throw new Error(`Unsupported locale: ${rawLocale}`);
  }
  return {
    emailDigest: Boolean(prefs.emailDigest),
    locale: rawLocale,
  };
}

async function savePreferences(store, userId, prefs) {
  const normalized = normalizePreferences(prefs);
  await store.putPreferences(userId, normalized);
  return normalized;
}

module.exports = { ALLOWED_LOCALES, normalizePreferences, savePreferences };
