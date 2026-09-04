"""ShareValue air adapter.

Implements `AirSupplierAdapter`. The generic product `search` is explicitly
unsupported — flight is its own domain and goes through `FlightSearchService`.
"""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

from integrations.base import (
    BaseSupplierAdapter,
    BookingRequest,
    BookingResponse,
    CancellationRequest,
    CancellationResponse,
    SearchRequest,
    SearchResponse,
    SupplierCapabilities,
)
from integrations.base.errors import (
    SupplierBookingError,
    SupplierNotSupportedError,
    SupplierPriceChangedError,
    SupplierSoldOutError,
)
from integrations.base.models import (
    FlightOffer,
    FlightSearchRequest,
    Money,
    SupplierSource,
)
from integrations.sharevalue.config import ShareValueConfig
from integrations.sharevalue.fixtures import build_offers
from integrations.sharevalue.mapper import to_offer

_CAPS = SupplierCapabilities(
    search=True,
    content=False,
    availability=True,
    pricing=True,
    booking=True,
    cancellation=True,
    modification=True,
    refund=True,
    webhook=False,
)


class ShareValueAirMockAdapter(BaseSupplierAdapter):
    source = SupplierSource.SHAREVALUE
    capabilities = _CAPS

    def __init__(self, *, supports_ticketing: bool = True) -> None:
        super().__init__()
        self._supports_ticketing = supports_ticketing
        self._offers: dict[str, FlightOffer] = {}
        self._pnrs: dict[str, BookingResponse] = {}

    # -- generic product surface is not applicable to an air specialist -- #
    async def search(self, request: SearchRequest) -> SearchResponse:
        raise SupplierNotSupportedError(
            "ShareValue is air-only; use FlightSearchService", supplier=self.source.value
        )

    # -- air surface ---------------------------------------------------- #
    async def search_flights(self, request: FlightSearchRequest) -> list[FlightOffer]:
        raw = build_offers(
            request.origin, request.destination, request.departure_date, request.return_date
        )
        offers = [to_offer(o, supports_ticketing=self._supports_ticketing) for o in raw]
        for o in offers:
            self._offers[o.offer_id] = o
        return offers

    async def reprice_flight(self, offer: FlightOffer) -> FlightOffer:
        known = self._offers.get(offer.offer_id)
        base = known or offer
        fresh = base.model_copy(deep=True)
        fresh.fare_timestamp = datetime.now(UTC)
        # deterministic: the "1STOP" lite fare moves on revalidation
        if offer.offer_id.endswith("1STOP"):
            fresh.total_price = Decimal(base.total_price) + Decimal("35.00")
        self._offers[offer.offer_id] = fresh
        return fresh

    async def create_flight_booking(
        self, offer: FlightOffer, request: BookingRequest
    ) -> BookingResponse:
        if request.idempotency_key in self._pnrs:
            return self._pnrs[request.idempotency_key]

        current = self._offers.get(offer.offer_id, offer)
        if request.expected_amount is not None and Decimal(request.expected_amount) != Decimal(
            current.total_price
        ):
            raise SupplierPriceChangedError(
                "fare changed before ticketing",
                supplier=self.source.value,
                old_amount=float(request.expected_amount),
                new_amount=float(current.total_price),
                currency=current.currency,
            )
        if not request.passengers:
            raise SupplierBookingError("passengers required for PNR", supplier=self.source.value)
        if current.ticketing_deadline and datetime.now(UTC) > current.ticketing_deadline:
            raise SupplierSoldOutError("ticketing deadline passed", supplier=self.source.value)

        pnr = "SV" + f"{abs(hash(request.idempotency_key)) % 1_000_000:06d}"
        ticketed = self._supports_ticketing
        resp = BookingResponse(
            source=self.source,
            supplier_booking_id=pnr,
            status="TICKETED" if ticketed else "RESERVED",
            confirmed=True,
            documents=[f"https://tickets.example/{pnr}-{i}.pdf" for i in range(len(request.passengers))]
            if ticketed
            else [],
            total_price=Money(amount=Decimal(current.total_price), currency=current.currency),
            ticketing_deadline=current.ticketing_deadline,
            supplier_fare_timestamp=current.fare_timestamp,
        )
        self._pnrs[request.idempotency_key] = resp
        return resp

    async def cancel_flight_booking(self, request: CancellationRequest) -> CancellationResponse:
        return CancellationResponse(
            source=self.source,
            supplier_booking_id=request.supplier_booking_id,
            cancelled=True,
            refund_status="REFUND_PENDING",
        )

    async def cancel_booking(self, request: CancellationRequest) -> CancellationResponse:
        return await self.cancel_flight_booking(request)


class ShareValueAirAdapter(BaseSupplierAdapter):
    """Live adapter skeleton — see README + Section 34 questions."""

    source = SupplierSource.SHAREVALUE
    capabilities = SupplierCapabilities(search=True, pricing=True, booking=True, cancellation=True)

    def __init__(self, config: ShareValueConfig | None = None) -> None:
        super().__init__()
        self._cfg = config or ShareValueConfig()

    async def search(self, request: SearchRequest) -> SearchResponse:
        raise SupplierNotSupportedError("air only", supplier=self.source.value)

    async def search_flights(  # pragma: no cover
        self, request: FlightSearchRequest
    ) -> list[FlightOffer]:
        raise NotImplementedError(
            "TODO: VERIFY_EXTERNAL_API — ShareValue Smart Booking search not confirmed"
        )

    async def reprice_flight(self, offer: FlightOffer) -> FlightOffer:  # pragma: no cover
        raise NotImplementedError("TODO: VERIFY_EXTERNAL_API — ShareValue reprice not confirmed")

    async def create_flight_booking(  # pragma: no cover
        self, offer: FlightOffer, request: BookingRequest
    ) -> BookingResponse:
        raise NotImplementedError("TODO: VERIFY_EXTERNAL_API — ShareValue PNR/ticket not confirmed")

    async def cancel_flight_booking(  # pragma: no cover
        self, request: CancellationRequest
    ) -> CancellationResponse:
        raise NotImplementedError("TODO: VERIFY_EXTERNAL_API — ShareValue cancel not confirmed")
