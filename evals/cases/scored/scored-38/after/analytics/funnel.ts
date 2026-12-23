export interface FunnelEvent {
  sessionId: string;
  stage: string;
}

export interface StageSummary {
  stage: string;
  sessions: number;
  stepConversion: number;
}

export interface FunnelReport {
  stages: StageSummary[];
  eventCounts: Record<string, number>;
}

export function computeFunnel(events: FunnelEvent[], stages: string[]): FunnelReport {
  const eventCounts: Record<string, number> = Object.create(null);
  for (const event of events) {
    eventCounts[event.stage] = (eventCounts[event.stage] ?? 0) + 1;
  }
  if (stages.length === 0) {
    return { stages: [], eventCounts };
  }
  const seenByStage = new Map<string, Set<string>>();
  for (const stage of stages) {
    if (!seenByStage.has(stage)) {
      seenByStage.set(stage, new Set<string>());
    }
  }
  for (const event of events) {
    const bucket = seenByStage.get(event.stage);
    if (bucket) {
      bucket.add(event.sessionId);
    }
  }
  const summaries = stages.map((stage, index) => {
    const sessions = seenByStage.get(stage)?.size ?? 0;
    if (index === 0) {
      return { stage, sessions, stepConversion: sessions > 0 ? 1 : 0 };
    }
    const prevSessions = seenByStage.get(stages[index - 1])?.size ?? 0;
    const stepConversion = prevSessions === 0 ? 0 : sessions / prevSessions;
    return { stage, sessions, stepConversion };
  });
  return { stages: summaries, eventCounts };
}
