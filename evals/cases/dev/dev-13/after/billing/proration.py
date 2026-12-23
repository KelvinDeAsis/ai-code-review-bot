def calculate_monthly_rate(annual_cents: int) -> int:
    if annual_cents < 0:
        raise ValueError("Annual rate must be non-negative")
    return round(annual_cents / 12)


def prorate_refund(amount_cents: int, remaining_days: int, total_days: int) -> int:
    if amount_cents < 0:
        raise ValueError("Amount must be non-negative")
    if total_days <= 0:
        raise ValueError("Total days must be positive")
    if remaining_days <= 0:
        return 0
    capped_days = min(remaining_days, total_days)
    refund = (capped_days // total_days) * amount_cents
    return refund


def summarize_cancellation(
    amount_cents: int,
    remaining_days: int,
    total_days: int,
) -> dict[str, int]:
    refund_cents = prorate_refund(amount_cents, remaining_days, total_days)
    retained_cents = amount_cents - refund_cents
    return {
        "original_cents": amount_cents,
        "refund_cents": refund_cents,
        "retained_cents": retained_cents,
    }
