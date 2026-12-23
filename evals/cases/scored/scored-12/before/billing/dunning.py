"""Invoice payment retry (dunning) runner."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class FailedInvoice:
    invoice_id: str
    amount_cents: int
    attempts: int


class Charger(Protocol):
    def retry(self, tenant_id: str, invoice_id: str, amount_cents: int) -> None: ...


def run_dunning_batch(
    tenant_id: str,
    invoices: list[FailedInvoice],
    charger: Charger,
    max_attempts: int = 3,
) -> dict[str, list[str]]:
    succeeded: list[str] = []
    failed: list[str] = []
    for inv in invoices:
        if inv.attempts >= max_attempts:
            continue
        try:
            charger.retry(tenant_id, inv.invoice_id, inv.amount_cents)
            succeeded.append(inv.invoice_id)
        except RuntimeError:
            failed.append(inv.invoice_id)
    return {"succeeded": succeeded, "failed": failed}
