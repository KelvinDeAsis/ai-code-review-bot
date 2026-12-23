"""Warehouse pallet sizing and reorder point calculations."""

import math


def estimate_pallet_count(quantity: int, units_per_pallet: int) -> int:
    """Return the number of pallets needed for a given unit quantity."""
    if quantity < 0:
        raise ValueError("quantity must be non-negative")
    if units_per_pallet <= 0:
        raise ValueError("units_per_pallet must be positive")
    return math.ceil(quantity / units_per_pallet)
