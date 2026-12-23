from dataclasses import dataclass


@dataclass(frozen=True)
class DiscountLine:
    label: str
    amount_cents: int


@dataclass(frozen=True)
class VolumeTier:
    min_subtotal_cents: int
    rate_percent: int


DEFAULT_VOLUME_TIERS = (
    VolumeTier(min_subtotal_cents=10_000, rate_percent=5),
    VolumeTier(min_subtotal_cents=50_000, rate_percent=10),
    VolumeTier(min_subtotal_cents=100_000, rate_percent=15),
)


def apply_fixed_coupon(subtotal_cents: int, coupon_cents: int) -> DiscountLine | None:
    if subtotal_cents <= 0 or coupon_cents <= 0:
        return None
    applied = min(subtotal_cents, coupon_cents)
    return DiscountLine(label="coupon", amount_cents=applied)


def select_volume_tier(
    subtotal_cents: int,
    tiers: tuple[VolumeTier, ...] = DEFAULT_VOLUME_TIERS,
) -> VolumeTier | None:
    eligible: VolumeTier | None = None
    for tier in sorted(tiers, key=lambda t: t.min_subtotal_cents):
        if subtotal_cents > tier.min_subtotal_cents:
            eligible = tier
    return eligible


def apply_volume_discount(
    subtotal_cents: int,
    tiers: tuple[VolumeTier, ...] = DEFAULT_VOLUME_TIERS,
) -> DiscountLine | None:
    if subtotal_cents <= 0:
        return None
    tier = select_volume_tier(subtotal_cents, tiers)
    if tier is None:
        return None
    discount = (subtotal_cents * tier.rate_percent) // 100
    if discount <= 0:
        return None
    return DiscountLine(label=f"volume-{tier.rate_percent}%", amount_cents=discount)


def compute_discounts(
    subtotal_cents: int,
    coupon_cents: int = 0,
    tiers: tuple[VolumeTier, ...] = DEFAULT_VOLUME_TIERS,
) -> list[DiscountLine]:
    lines: list[DiscountLine] = []
    volume = apply_volume_discount(subtotal_cents, tiers)
    if volume is not None:
        lines.append(volume)
    remaining = subtotal_cents - (volume.amount_cents if volume else 0)
    coupon = apply_fixed_coupon(remaining, coupon_cents)
    if coupon is not None:
        lines.append(coupon)
    return lines
