export interface FunnelEvent {
  sessionId: string;
  stage: string;
}

export interface StageSummary {
  stage: string;
  sessions: number;
  stepConversion: number;
}

export function computeFunnel(events: FunnelEvent[], stages: string[]): StageSummary[] {
  if (stages.length === 0) {
    return [];
  }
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
    const sessions = seenByStage.get(stage)?.size ?? 0;
    if (index === 0) {
      return { stage, sessions, stepConversion: sessions > 0 ? 1 : 0 };
    }
    const prevSessions = seenByStage.get(stages[index - 1])?.size ?? 0;
    const stepConversion = prevSessions === 0 ? 0 : sessions / prevSessions;
    return { stage, sessions, stepConversion };
  });
}
