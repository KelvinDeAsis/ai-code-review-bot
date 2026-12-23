"use strict";

function isPlainObject(value) {
  if (value === null || typeof value !== "object") {
    return false;
  }
  const prototype = Object.getPrototypeOf(value);
  return prototype === Object.prototype || prototype === null;
}

// Both attribute objects come from JSON. The caller persists the attributes and audit event together.
function prepareAttributeUpdate(sku, actorId, attributes, patch) {
  if (!isPlainObject(attributes) || !isPlainObject(patch)) {
    throw new TypeError("Attributes and patch must be objects");
  }
  const changedPaths = Object.keys(patch).map((key) => [key]);
  return {
    attributes: structuredClone({ ...attributes, ...patch }),
    auditEvent: { type: "inventory.attributes.updated", sku, actorId, changedPaths },
  };
}

module.exports = { prepareAttributeUpdate };
