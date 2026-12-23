"""Warehouse replenishment transfer planning."""

from dataclasses import dataclass

from inventory.units import PackageSpec, case_weight_grams, pallet_tare_grams


@dataclass(frozen=True)
class TransferLine:
    spec: PackageSpec
    case_count: int


def split_into_pallets(
    lines: list[TransferLine],
    max_cases_per_pallet: int,
    max_weight_kg: float = 1000.0,
    pallet_type: str = "standard",
) -> list[list[TransferLine]]:
    """Group transfer lines into pallets bounded by case count and gross weight."""
    if max_cases_per_pallet <= 0:
        raise ValueError("max_cases_per_pallet must be positive")
    if max_weight_kg <= 0:
        raise ValueError("max_weight_kg must be positive")
    if not lines:
        return []

    tare = pallet_tare_grams(pallet_type)
    pallets: list[list[TransferLine]] = []
    current: list[TransferLine] = []
    current_cases = 0
    current_weight_grams = tare

    for line in lines:
        if line.case_count <= 0:
            raise ValueError(f"Invalid case count for {line.spec.sku}")
        line_weight = case_weight_grams(line.spec, line.case_count)
        exceeds_cases = current_cases + line.case_count > max_cases_per_pallet
        exceeds_weight = current_weight_grams + line_weight > max_weight_kg
        if current and (exceeds_cases or exceeds_weight):
            pallets.append(current)
            current = []
            current_cases = 0
            current_weight_grams = tare
        current.append(line)
        current_cases += line.case_count
        current_weight_grams += line_weight

    if current:
        pallets.append(current)
    return pallets
