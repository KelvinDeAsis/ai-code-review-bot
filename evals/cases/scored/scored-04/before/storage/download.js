"use strict";

const fs = require("fs");
const path = require("path");
const { resolveTenantFile } = require("./paths");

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

module.exports = { readTenantFile };
