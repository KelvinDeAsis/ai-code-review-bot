"use strict";

async function updateProfile(store, userId, patch) {
  const existing = await store.getUser(userId);
  if (!existing) {
    throw new Error(`User not found: ${userId}`);
  }
  const updated = {
    ...existing,
    displayName: typeof patch.displayName === "string" ? patch.displayName.trim() : existing.displayName,
  };
  await store.putUser(userId, updated);
  return store.getProfileView(userId);
}

module.exports = { updateProfile };
