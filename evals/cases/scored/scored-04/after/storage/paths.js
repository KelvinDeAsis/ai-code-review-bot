"use strict";

const path = require("path");

function resolveTenantDir(storageRoot, tenantId) {
  if (!tenantId || !/^[a-zA-Z0-9_-]+$/.test(tenantId)) {
    throw new Error("Invalid tenant id");
  }
  const root = path.resolve(storageRoot);
  const tenantDir = path.resolve(root, tenantId);
  if (!tenantDir.startsWith(root + path.sep)) {
    throw new Error("Invalid tenant directory");
  }
  return tenantDir;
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
