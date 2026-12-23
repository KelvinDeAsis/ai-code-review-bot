"use strict";

const { savePreferences } = require("./preferences");

async function updateProfile(store, userId, patch) {
  if (patch.preferences !== undefined) {
    return store.transaction((transaction) => persistProfile(transaction, userId, patch));
  }
  return persistProfile(store, userId, patch);
}

async function persistProfile(store, userId, patch) {
  const existing = await store.getUser(userId);
  if (!existing) {
    throw new Error(`User not found: ${userId}`);
  }
  const displayName =
    typeof patch.displayName === "string" ? patch.displayName.trim() : existing.displayName;
  if (typeof patch.displayName === "string" && !displayName) {
    throw new Error("displayName cannot be empty");
  }
  const updated = { ...existing, displayName };
  await store.putUser(userId, updated);
  if (patch.preferences !== undefined) {
    savePreferences(store, userId, patch.preferences);
  }
  return await store.getProfileView(userId);
}

module.exports = { updateProfile };
