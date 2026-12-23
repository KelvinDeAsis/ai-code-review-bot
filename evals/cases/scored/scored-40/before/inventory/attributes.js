"use strict";

function isPlainObject(value) {
  return value !== null && typeof value === "object" && !Array.isArray(value);
}

function applyAttributePatch(target, patch) {
  const result = { ...target };
  for (const key of Object.keys(patch)) {
    result[key] = patch[key];
  }
  return result;
}

module.exports = { isPlainObject, applyAttributePatch };
