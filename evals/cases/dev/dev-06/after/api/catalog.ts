import { PriceCache, PriceEntry } from "../cache/priceCache";

export interface BasePrice {
  sku: string;
  amountCents: number;
  currency: string;
}

export interface PriceRepository {
  fetchBySku(sku: string): Promise<BasePrice | null>;
}

export async function getBasePrice(
  repo: PriceRepository,
  sku: string,
): Promise<BasePrice | null> {
  return repo.fetchBySku(sku);
}

export async function getQuotedPrice(
  repo: PriceRepository,
  cache: PriceCache,
  sku: string,
  promoPercent: number = 0,
): Promise<PriceEntry | null> {
  let entry = cache.get(sku);
  if (!entry) {
    const fresh = await repo.fetchBySku(sku);
    if (!fresh) {
      return null;
    }
    entry = {
      sku: fresh.sku,
      amountCents: fresh.amountCents,
      currency: fresh.currency,
      updatedAt: Date.now(),
    };
    cache.set(entry);
  }
  if (promoPercent > 0 && promoPercent <= 100) {
    entry.amountCents = Math.round(entry.amountCents * (1 - promoPercent / 100));
  }
  return entry;
}
