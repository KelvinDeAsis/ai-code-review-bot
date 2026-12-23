from dataclasses import dataclass


@dataclass(frozen=True)
class DiscountLine:
    label: str
    amount_cents: int


def apply_fixed_coupon(subtotal_cents: int, coupon_cents: int) -> DiscountLine | None:
    if subtotal_cents <= 0 or coupon_cents <= 0:
        return None
    applied = min(subtotal_cents, coupon_cents)
    return DiscountLine(label="coupon", amount_cents=applied)
