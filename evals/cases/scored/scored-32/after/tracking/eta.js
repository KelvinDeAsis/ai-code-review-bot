"use strict";

const { addUtcDays, daysBetweenUtc } = require("./dates");

function formatDelayBadge(expectedIso, actualIso) {
  const diff = daysBetweenUtc(expectedIso, actualIso);
  if (diff < 0) {
    return `early-${Math.abs(diff)}d`;
  }
  if (diff === 0) {
    return "on-time";
  }
  return `delayed-${diff}d`;
}

function computeEtaWindow(dispatchIso, minTransitDays, maxTransitDays) {
  if (
    !Number.isInteger(minTransitDays) ||
    !Number.isInteger(maxTransitDays) ||
    minTransitDays < 0 ||
    maxTransitDays < minTransitDays
  ) {
    throw new Error("Invalid transit day bounds");
  }
  return {
    earliest: addUtcDays(dispatchIso, minTransitDays),
    latest: addUtcDays(dispatchIso, maxTransitDays),
  };
}

function sortMilestones(milestones) {
  return [...milestones].sort((a, b) => a.occurredAt.localeCompare(b.occurredAt));
}

module.exports = { formatDelayBadge, computeEtaWindow, sortMilestones };
