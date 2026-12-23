"""Warehouse pallet sizing and reorder point calculations."""


def estimate_pallet_count(quantity: int, units_per_pallet: int) -> int:
    """Return the number of pallets needed for a given unit quantity."""
    if quantity < 0:
        raise ValueError("quantity must be non-negative")
    if units_per_pallet <= 0:
        raise ValueError("units_per_pallet must be positive")
    if quantity == 0:
        return 0
    return (quantity + units_per_pallet - 1) // units_per_pallet


def reorder_point(daily_demand: int, lead_time_days: int, safety_stock: int) -> int:
    """Compute the inventory threshold that triggers a replenishment order."""
    if daily_demand < 0 or lead_time_days < 0 or safety_stock < 0:
        raise ValueError("reorder parameters must be non-negative")
    return daily_demand * lead_time_days + safety_stock
