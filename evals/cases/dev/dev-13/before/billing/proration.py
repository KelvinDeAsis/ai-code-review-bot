def calculate_monthly_rate(annual_cents: int) -> int:
    if annual_cents < 0:
        raise ValueError("Annual rate must be non-negative")
    return round(annual_cents / 12)
