import { EntitlementCache, type CachedEntitlements } from "./cache";

export interface EntitlementRepo {
  getOrgPlan(orgId: string): Promise<string | null>;
  getPlanFeatures(planId: string): Promise<string[]>;
  setOrgPlan(orgId: string, planId: string): Promise<void>;
}

export class EntitlementService {
  constructor(
    private readonly repo: EntitlementRepo,
    private readonly cache: EntitlementCache,
  ) {}

  async hasFeature(orgId: string, feature: string): Promise<boolean> {
    const entry = await this.loadEntitlements(orgId);
    if (!entry) {
      return false;
    }
    return entry.features.has(feature);
  }

  private async loadEntitlements(orgId: string): Promise<CachedEntitlements | null> {
    const cached = this.cache.get(orgId);
    if (cached) {
      return cached;
    }
    const planId = await this.repo.getOrgPlan(orgId);
    if (!planId) {
      return null;
    }
    const features = new Set(await this.repo.getPlanFeatures(planId));
    const entry: CachedEntitlements = { planId, features };
    this.cache.set(orgId, entry);
    return entry;
  }
}
