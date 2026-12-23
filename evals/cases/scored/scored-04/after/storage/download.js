"use strict";

const fs = require("fs");
const path = require("path");
const { resolveStoragePath, resolveTenantDir, resolveTenantFile } = require("./paths");

function readTenantFile(storageRoot, tenantId, filename) {
  const filePath = resolveTenantFile(storageRoot, tenantId, filename);
  return readStorageFile(filePath);
}

function readStorageFile(filePath) {
  const realPath = fs.realpathSync(filePath);
  if (path.relative(filePath, realPath) !== "") {
    throw new Error("Requested path uses a symbolic link");
  }
  const stat = fs.statSync(realPath);
  if (!stat.isFile()) {
    throw new Error("Requested path is not a regular file");
  }
  return {
    path: filePath,
    size: stat.size,
    content: fs.readFileSync(realPath),
  };
}

function readBundleEntries(storageRoot, tenantId, entryPaths) {
  if (!Array.isArray(entryPaths) || entryPaths.length === 0) {
    return [];
  }
  const tenantDir = resolveTenantDir(storageRoot, tenantId);
  return entryPaths.map((entry) => {
    const filePath = resolveStoragePath(tenantDir, entry);
    const { content } = readStorageFile(filePath);
    return { entry, content };
  });
}

module.exports = { readTenantFile, readBundleEntries };
