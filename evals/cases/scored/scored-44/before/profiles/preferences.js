"use strict";

function normalizePreferences(prefs) {
  return {
    emailDigest: Boolean(prefs.emailDigest),
    locale: typeof prefs.locale === "string" && prefs.locale.trim() ? prefs.locale.trim() : "en-US",
  };
}

function savePreferences(store, userId, prefs) {
  const normalized = normalizePreferences(prefs);
  return store.putPreferences(userId, normalized);
}

module.exports = { normalizePreferences, savePreferences };
