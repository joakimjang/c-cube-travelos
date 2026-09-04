"""Air-specialist adapter contract (Section 7).

Flight is a distinct domain: search returns `FlightOffer`s (not `Product`s),
fares are perishable, and booking is a PNR -> ticket flow. An air supplier
implements `AirSupplierAdapter` *in addition to* the base `SupplierAdapter`
surface it can support.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from integrations.base.capabilities import SupplierCapabilities
from integrations.base.models import (
    BookingRequest,
    BookingResponse,
    CancellationRequest,
    CancellationResponse,
    FlightOffer,
    FlightSearchRequest,
    SupplierSource,
)


@runtime_checkable
class AirSupplierAdapter(Protocol):
    source: SupplierSource
    capabilities: SupplierCapabilities

    async def search_flights(self, request: FlightSearchRequest) -> list[FlightOffer]: ...

    async def reprice_flight(self, offer: FlightOffer) -> FlightOffer:
        """Revalidate a specific offer. Returns the fresh offer (price may differ)."""
        ...

    async def create_flight_booking(
        self, offer: FlightOffer, request: BookingRequest
    ) -> BookingResponse:
        """Create PNR and (where the fare/capability allows) issue the ticket."""
        ...

    async def cancel_flight_booking(
        self, request: CancellationRequest
    ) -> CancellationResponse: ...
