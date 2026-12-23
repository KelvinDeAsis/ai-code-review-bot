"use strict";

const { daysBetweenUtc } = require("./dates");

function formatDelayBadge(expectedIso, actualIso) {
  const diff = daysBetweenUtc(expectedIso, actualIso);
  if (diff <= 0) {
    return "on-time";
  }
  return `delayed-${diff}d`;
}

module.exports = { formatDelayBadge };
