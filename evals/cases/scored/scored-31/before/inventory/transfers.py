"""Warehouse replenishment transfer planning."""

from dataclasses import dataclass

from inventory.units import PackageSpec


@dataclass(frozen=True)
class TransferLine:
    spec: PackageSpec
    case_count: int


def split_into_pallets(lines: list[TransferLine], max_cases_per_pallet: int) -> list[list[TransferLine]]:
    """Group transfer lines into pallets bounded by case count."""
    if max_cases_per_pallet <= 0:
        raise ValueError("max_cases_per_pallet must be positive")
    if not lines:
        return []

    pallets: list[list[TransferLine]] = []
    current: list[TransferLine] = []
    current_cases = 0

    for line in lines:
        if line.case_count <= 0:
            raise ValueError(f"Invalid case count for {line.spec.sku}")
        if line.case_count > max_cases_per_pallet:
            raise ValueError(f"Transfer line cannot fit on a pallet: {line.spec.sku}")
        if current and current_cases + line.case_count > max_cases_per_pallet:
            pallets.append(current)
            current = []
            current_cases = 0
        current.append(line)
        current_cases += line.case_count

    if current:
        pallets.append(current)
    return pallets
