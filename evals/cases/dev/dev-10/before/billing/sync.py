from typing import Protocol


class InvoiceStore(Protocol):
    def update_status(self, invoice_id: str, status: str) -> None: ...


class PaymentGateway(Protocol):
    def fetch_payment_status(self, invoice_id: str) -> str: ...


def normalize_status(raw_status: str) -> str:
    return raw_status.strip().lower()
