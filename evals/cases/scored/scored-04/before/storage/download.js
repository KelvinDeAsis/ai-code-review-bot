"use strict";

const fs = require("fs");
const { resolveTenantFile } = require("./paths");

function readTenantFile(storageRoot, tenantId, filename) {
  const filePath = resolveTenantFile(storageRoot, tenantId, filename);
  if (!fs.existsSync(filePath)) {
    const err = new Error("File not found");
    err.code = "ENOENT";
    throw err;
  }
  const stat = fs.statSync(filePath);
  if (!stat.isFile()) {
    throw new Error("Requested path is not a regular file");
  }
  return {
    path: filePath,
    size: stat.size,
    content: fs.readFileSync(filePath),
  };
}

module.exports = { readTenantFile };
