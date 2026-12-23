from dataclasses import dataclass


@dataclass(frozen=True)
class TransferJob:
    src_id: str
    dst_id: str
    amount_cents: int
