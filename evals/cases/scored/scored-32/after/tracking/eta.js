"use strict";

const { addUtcDays, daysBetweenUtc, parseIsoDateParts } = require("./dates");

const ISO_TIMESTAMP = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2}(?:\.(\d+))?)?(?:Z|[+-]\d{2}:\d{2})$/;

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
  const dated = milestones.map((milestone) => {
    const { occurredAt } = milestone;
    const match = typeof occurredAt === "string" ? ISO_TIMESTAMP.exec(occurredAt) : null;
    if (!match) {
      throw new Error("Milestones require an ISO timestamp with a UTC offset");
    }
    parseIsoDateParts(occurredAt.slice(0, 10));
    const time = Date.parse(occurredAt);
    if (!Number.isFinite(time)) {
      throw new Error(`Invalid milestone timestamp: ${occurredAt}`);
    }
    const subMillisecond = (match[1] ?? "").slice(3).replace(/0+$/, "");
    return { milestone, time, subMillisecond };
  });
  dated.sort((a, b) => {
    if (a.time !== b.time) {
      return a.time - b.time;
    }
    if (a.subMillisecond === b.subMillisecond) {
      return 0;
    }
    return a.subMillisecond < b.subMillisecond ? -1 : 1;
  });
  return dated.map(({ milestone }) => milestone);
}

module.exports = { formatDelayBadge, computeEtaWindow, sortMilestones };
