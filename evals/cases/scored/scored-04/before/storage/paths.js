"use strict";

const fs = require("fs");
const path = require("path");

function resolveTenantDir(storageRoot, tenantId) {
  if (!tenantId || !/^[a-zA-Z0-9_-]+$/.test(tenantId)) {
    throw new Error("Invalid tenant id");
  }
  return path.join(fs.realpathSync(storageRoot), tenantId);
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
