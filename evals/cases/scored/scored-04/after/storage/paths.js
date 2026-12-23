"use strict";

const fs = require("fs");
const path = require("path");

function resolveTenantDir(storageRoot, tenantId) {
  if (!tenantId || !/^[a-zA-Z0-9_-]+$/.test(tenantId)) {
    throw new Error("Invalid tenant id");
  }
  return path.join(fs.realpathSync(storageRoot), tenantId);
}

function resolveStoragePath(baseDir, relativePath) {
  if (typeof relativePath !== "string" || !relativePath || relativePath.includes("\0")) {
    throw new Error("Invalid path");
  }
  const normalizedBase = path.resolve(baseDir);
  const candidate = path.resolve(normalizedBase, relativePath);
  if (!candidate.startsWith(normalizedBase)) {
    throw new Error("Path escapes storage directory");
  }
  return candidate;
}

function resolveTenantFile(storageRoot, tenantId, filename) {
  const tenantDir = resolveTenantDir(storageRoot, tenantId);
  return resolveStoragePath(tenantDir, filename);
}

module.exports = { resolveTenantDir, resolveStoragePath, resolveTenantFile };
