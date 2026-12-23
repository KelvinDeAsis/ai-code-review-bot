export const DEFAULT_PREFERENCES = {
  theme: "light",
  locale: "en-US",
  notifications: {
    email: true,
    digest: "weekly",
  },
};

function isPlainObject(value) {
  return value !== null && typeof value === "object" && !Array.isArray(value);
}

export function mergePreferences(target, patch) {
  for (const key of Object.keys(patch)) {
    const incoming = patch[key];
    if (isPlainObject(incoming)) {
      if (!isPlainObject(target[key])) {
        target[key] = {};
      }
      mergePreferences(target[key], incoming);
    } else {
      target[key] = incoming;
    }
  }
  return target;
}

export function applyPreferencesUpdate(current, rawJson) {
  const parsed = JSON.parse(rawJson);
  if (!isPlainObject(parsed)) {
    throw new Error("Preferences payload must be a JSON object");
  }
  return mergePreferences(current, parsed);
}
