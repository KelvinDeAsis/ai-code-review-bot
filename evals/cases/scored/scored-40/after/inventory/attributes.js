"use strict";

function isPlainObject(value) {
  if (value === null || typeof value !== "object") {
    return false;
  }
  const prototype = Object.getPrototypeOf(value);
  return prototype === Object.prototype || prototype === null;
}

function mergeDeep(target, source) {
  for (const key of Object.keys(source)) {
    const incoming = source[key];
    if (isPlainObject(incoming) && isPlainObject(target[key])) {
      mergeDeep(target[key], incoming);
    } else if (isPlainObject(incoming)) {
      target[key] = mergeDeep({}, incoming);
    } else {
      target[key] = incoming;
    }
  }
  return target;
}

function applyAttributePatch(target, patch) {
  const base = isPlainObject(target) ? structuredClone(target) : {};
  if (!isPlainObject(patch)) {
    throw new TypeError("Attribute patch must be a plain object");
  }
  return mergeDeep(base, patch);
}

module.exports = { isPlainObject, mergeDeep, applyAttributePatch };
