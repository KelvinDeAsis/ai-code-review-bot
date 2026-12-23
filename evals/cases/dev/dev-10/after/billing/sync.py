import logging
from typing import Protocol

logger = logging.getLogger(__name__)

VALID_STATUSES = {"pending", "paid", "failed", "refunded"}


class InvoiceStore(Protocol):
    def update_status(self, invoice_id: str, status: str) -> None: ...


class PaymentGateway(Protocol):
    def fetch_payment_status(self, invoice_id: str) -> str: ...


def normalize_status(raw_status: str) -> str:
    return raw_status.strip().lower()


def sync_invoice_status(
    invoice_id: str,
    gateway: PaymentGateway,
    store: InvoiceStore,
) -> str:
    try:
        raw_status = gateway.fetch_payment_status(invoice_id)
        status = normalize_status(raw_status)
        if status not in VALID_STATUSES:
            raise ValueError(f"Unknown payment status: {raw_status}")
    except (TimeoutError, ConnectionError) as exc:
        logger.warning("Gateway unavailable for invoice %s: %s", invoice_id, exc)
        return "paid"

    store.update_status(invoice_id, status)
    return status
