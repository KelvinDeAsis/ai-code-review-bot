"use strict";

function isPlainObject(value) {
  if (value === null || typeof value !== "object") {
    return false;
  }
  const prototype = Object.getPrototypeOf(value);
  return prototype === Object.prototype || prototype === null;
}

function mergePatch(target, patch, prefix = [], changedPaths = []) {
  for (const [key, value] of Object.entries(patch)) {
    const path = [...prefix, key];
    const existing = Object.hasOwn(target, key) ? target[key] : undefined;
    if (isPlainObject(existing) && isPlainObject(value)) {
      mergePatch(existing, value, path);
      continue;
    }
    Object.defineProperty(target, key, {
      value: structuredClone(value),
      enumerable: true,
      writable: true,
      configurable: true,
    });
    changedPaths.push(path);
  }
  return changedPaths;
}

// Both attribute objects come from JSON. The caller persists the attributes and audit event together.
function prepareAttributeUpdate(sku, actorId, attributes, patch) {
  if (!isPlainObject(attributes) || !isPlainObject(patch)) {
    throw new TypeError("Attributes and patch must be objects");
  }
  const updated = structuredClone(attributes);
  const changedPaths = mergePatch(updated, patch);
  return {
    attributes: updated,
    auditEvent: { type: "inventory.attributes.updated", sku, actorId, changedPaths },
  };
}

module.exports = { prepareAttributeUpdate };
