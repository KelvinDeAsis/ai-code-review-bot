"""Carrier API client helpers for delivery tracking."""

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class CarrierStatus:
    tracking_number: str
    state: str
    location: str


class HttpTransport(Protocol):
    def get_json(self, url: str, timeout_sec: float) -> dict[str, str]: ...


def fetch_carrier_status(
    transport: HttpTransport,
    base_url: str,
    tracking_number: str,
    timeout_sec: float = 5.0,
) -> CarrierStatus | None:
    """Fetch the latest status for a shipment from the carrier API."""
    url = f"{base_url.rstrip('/')}/shipments/{tracking_number}"
    try:
        payload = transport.get_json(url, timeout_sec=timeout_sec)
    except (TimeoutError, OSError):
        return None
    return CarrierStatus(
        tracking_number=tracking_number,
        state=payload["state"],
        location=payload.get("location", ""),
    )
