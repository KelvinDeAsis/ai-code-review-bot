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
