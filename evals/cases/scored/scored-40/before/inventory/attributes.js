"use strict";

function isPlainObject(value) {
  return value !== null && typeof value === "object" && !Array.isArray(value);
}

function applyAttributePatch(target, patch) {
  return { ...target, ...patch };
}

module.exports = { isPlainObject, applyAttributePatch };
