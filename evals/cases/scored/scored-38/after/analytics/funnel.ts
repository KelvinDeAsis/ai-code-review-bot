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
  eventCounts: Partial<Record<string, number>>;
}

export function computeFunnelReport(events: FunnelEvent[], stages: string[]): FunnelReport {
  const eventCounts: Partial<Record<string, number>> = Object.create(null);
  for (const event of events) {
    eventCounts[event.stage] = (eventCounts[event.stage] ?? 0) + 1;
  }
  return { stages: computeFunnel(events, stages), eventCounts };
}

export function computeFunnel(events: FunnelEvent[], stages: string[]): StageSummary[] {
  const seenByStage = new Map<string, Set<string>>();
  for (const stage of stages) {
    seenByStage.set(stage, new Set<string>());
  }
  for (const event of events) {
    const bucket = seenByStage.get(event.stage);
    if (bucket) {
      bucket.add(event.sessionId);
    }
  }
  return stages.map((stage, index) => {
    const current = seenByStage.get(stage);
    const sessions = current?.size ?? 0;
    if (index === 0) {
      return { stage, sessions, stepConversion: sessions > 0 ? 1 : 0 };
    }
    const previous = seenByStage.get(stages[index - 1]);
    if (!previous?.size || !current) {
      return { stage, sessions, stepConversion: 0 };
    }
    let converted = 0;
    for (const sessionId of current) {
      if (previous.has(sessionId)) {
        converted += 1;
      }
    }
    const stepConversion = converted / previous.size;
    return { stage, sessions, stepConversion };
  });
}
