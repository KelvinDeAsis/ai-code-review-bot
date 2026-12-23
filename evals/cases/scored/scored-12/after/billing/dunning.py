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


class DunningRunner:
    def __init__(self, charger: Charger, max_attempts: int = 3) -> None:
        self.charger = charger
        self.max_attempts = max_attempts
        self._failed_ids: list[str] = []

    def run_for_tenant(
        self,
        tenant_id: str,
        invoices: list[FailedInvoice],
    ) -> dict[str, list[str]]:
        succeeded: list[str] = []
        for inv in invoices:
            if inv.attempts >= self.max_attempts:
                continue
            try:
                self.charger.retry(tenant_id, inv.invoice_id, inv.amount_cents)
                succeeded.append(inv.invoice_id)
            except RuntimeError:
                self._failed_ids.append(inv.invoice_id)
        return {"succeeded": succeeded, "failed": list(self._failed_ids)}


def run_dunning_batch(
    tenant_id: str,
    invoices: list[FailedInvoice],
    charger: Charger,
    max_attempts: int = 3,
) -> dict[str, list[str]]:
    return DunningRunner(charger, max_attempts).run_for_tenant(tenant_id, invoices)
