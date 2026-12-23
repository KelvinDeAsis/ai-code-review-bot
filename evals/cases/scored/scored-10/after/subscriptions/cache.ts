export interface CachedEntitlements {
  planId: string;
  features: ReadonlySet<string>;
}

export class EntitlementCache {
  private readonly entries = new Map<string, CachedEntitlements>();
  private revision = 0;

  get version(): number {
    return this.revision;
  }

  get(orgId: string): CachedEntitlements | undefined {
    return this.entries.get(orgId);
  }

  set(orgId: string, value: CachedEntitlements): void {
    this.entries.set(orgId, value);
  }

  delete(key: string): boolean {
    this.revision += 1;
    return this.entries.delete(key);
  }

  size(): number {
    return this.entries.size;
  }

  clear(): void {
    this.revision += 1;
    this.entries.clear();
  }
}
