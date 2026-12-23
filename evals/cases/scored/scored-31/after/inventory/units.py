"""Weight and packaging unit conversion helpers for warehouse stock."""

from dataclasses import dataclass


@dataclass(frozen=True)
class PackageSpec:
    sku: str
    unit_weight_grams: int
    units_per_case: int


def case_weight_grams(spec: PackageSpec, case_count: int) -> int:
    """Return total mass in grams for a given number of cases."""
    if case_count < 0:
        raise ValueError("case_count must be non-negative")
    if spec.unit_weight_grams < 0 or spec.units_per_case <= 0:
        raise ValueError("package dimensions must be valid positive values")
    return spec.unit_weight_grams * spec.units_per_case * case_count


def pallet_tare_grams(pallet_type: str) -> int:
    """Return empty pallet weight in grams for supported pallet types."""
    weights = {
        "standard": 22000,
        "euro": 25000,
        "light": 12000,
    }
    if pallet_type not in weights:
        raise ValueError(f"Unsupported pallet type: {pallet_type}")
    return weights[pallet_type]


def grams_to_kg(grams: int) -> float:
    """Convert a mass in grams to kilograms."""
    return grams / 1000.0


def validate_pallet_load(sku: str, gross_grams: int, limit_kg: float) -> None:
    """Reject an indivisible load that cannot fit on an empty pallet."""
    if grams_to_kg(gross_grams) > limit_kg:
        raise ValueError(f"Transfer line exceeds pallet gross weight: {sku}")
