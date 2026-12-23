"""Background synchronization for pending shipment statuses."""

from typing import Protocol

from tracking.carrier_client import CarrierStatus, HttpTransport, fetch_carrier_status


class ShipmentRepo(Protocol):
    def list_pending(self) -> list[tuple[str, str]]: ...
    def update_status(self, shipment_id: str, status: CarrierStatus) -> None: ...

    def mark_checked(self, shipment_id: str) -> None:
        """Remove a completed check from the pending queue."""
        ...


def sync_pending_shipments(
    repo: ShipmentRepo,
    transport: HttpTransport,
    base_url: str,
) -> int:
    """Poll the carrier API for each pending shipment and persist updates."""
    updated = 0
    for shipment_id, tracking_number in repo.list_pending():
        status = fetch_carrier_status(transport, base_url, tracking_number)
        if status is not None:
            repo.update_status(shipment_id, status)
            updated += 1
        repo.mark_checked(shipment_id)
    return updated
