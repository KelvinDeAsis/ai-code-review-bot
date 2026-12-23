export interface PriceEntry {
  sku: string;
  amountCents: number;
  currency: string;
  updatedAt: number;
}

export class PriceCache {
  private readonly store = new Map<string, PriceEntry>();

  constructor(private readonly ttlMs: number) {}

  get(sku: string, now: number = Date.now()): PriceEntry | undefined {
    const entry = this.store.get(sku);
    if (!entry) {
      return undefined;
    }
    if (now - entry.updatedAt > this.ttlMs) {
      this.store.delete(sku);
      return undefined;
    }
    return entry;
  }

  set(entry: PriceEntry): void {
    this.store.set(entry.sku, entry);
  }
}
