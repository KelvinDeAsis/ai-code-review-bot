export interface CachedEntitlements {
  planId: string;
  features: ReadonlySet<string>;
}

export class EntitlementCache {
  private readonly entries = new Map<string, CachedEntitlements>();

  get(orgId: string): CachedEntitlements | undefined {
    return this.entries.get(orgId);
  }

  set(orgId: string, value: CachedEntitlements): void {
    this.entries.set(orgId, value);
  }

  delete(key: string): boolean {
    return this.entries.delete(key);
  }

  size(): number {
    return this.entries.size;
  }

  clear(): void {
    this.entries.clear();
  }
}
