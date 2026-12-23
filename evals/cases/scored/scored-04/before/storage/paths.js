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

function resolveTenantFile(storageRoot, tenantId, filename) {
  if (!filename || filename.includes("\0")) {
    throw new Error("Invalid filename");
  }
  const tenantDir = resolveTenantDir(storageRoot, tenantId);
  const target = path.resolve(tenantDir, filename);
  if (!target.startsWith(tenantDir + path.sep)) {
    throw new Error("Path escapes tenant directory");
  }
  return target;
}

module.exports = { resolveTenantDir, resolveTenantFile };
