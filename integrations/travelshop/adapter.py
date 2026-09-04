"""TravelShop adapter — canonical `SupplierAdapter` implementation.

`TravelShopMockAdapter` is the default (offline, deterministic). `TravelShopAdapter`
is the live wiring skeleton; its request/response bodies are unverified and
raise `NotImplementedError` with a `TODO: VERIFY_EXTERNAL_API` marker.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

from integrations.base import (
    AvailabilityRequest,
    AvailabilityResponse,
    BaseSupplierAdapter,
    BookingRequest,
    BookingResponse,
    CancellationRequest,
    CancellationResponse,
    PricingRequest,
    PricingResponse,
    Product,
    SearchRequest,
    SearchResponse,
    SupplierCapabilities,
)
from integrations.base.errors import SupplierBookingError, SupplierSoldOutError
from integrations.base.models import AvailabilityWindow, Money, SupplierSource
from integrations.travelshop.config import TravelShopConfig
from integrations.travelshop.fixtures import MOCK_BY_ID, MOCK_PRODUCTS
from integrations.travelshop.mapper import to_pricing_response, to_product
from integrations.travelshop.models import TSPriceQuote

_CAPS = SupplierCapabilities(
    search=True,
    content=True,
    availability=True,
    pricing=True,
    booking=True,
    cancellation=True,
    modification=False,
    refund=False,
    webhook=False,
)


class TravelShopMockAdapter(BaseSupplierAdapter):
    source = SupplierSource.TRAVELSHOP
    capabilities = _CAPS

    def __init__(self) -> None:
        super().__init__()
        self._bookings: dict[str, BookingResponse] = {}

    async def search(self, request: SearchRequest) -> SearchResponse:
        self._require("search")
        needle = " ".join(
            filter(None, [request.query, request.destination, request.city, request.country])
        ).lower()
        matches = []
        for v in MOCK_PRODUCTS:
            hay = f"{v.name} {v.summary or ''} {v.cityName} {v.countryCode}".lower()
            if not needle or any(tok in hay for tok in needle.split()):
                matches.append(to_product(v))
        if request.product_types:
            wanted = set(request.product_types)
            matches = [p for p in matches if p.product_type in wanted]
        return SearchResponse(
            products=matches[: request.limit],
            source=SupplierSource.TRAVELSHOP,
            total=len(matches),
        )

    async def get_product(self, product_id: str) -> Product:
        self._require("content")
        v = MOCK_BY_ID.get(_strip(product_id))
        if v is None:
            raise SupplierSoldOutError("unknown product", supplier=self.source.value)
        return to_product(v)

    async def get_availability(
        self, product_id: str, request: AvailabilityRequest
    ) -> AvailabilityResponse:
        self._require("availability")
        v = MOCK_BY_ID.get(_strip(product_id))
        available = v is not None
        windows: list[AvailabilityWindow] = []
        if v is not None:
            day = request.start_date
            end = request.end_date or request.start_date
            while day <= end:
                # deterministic: sold out on Mondays
                slots = 0 if day.weekday() == 0 else 8
                windows.append(
                    AvailabilityWindow(
                        date=day,
                        slots=slots,
                        times=["09:00", "14:00"] if slots else [],
                        price=Money(amount=Decimal(str(v.netPrice or 0)), currency=v.currency),
                    )
                )
                day += timedelta(days=1)
            available = any(w.slots for w in windows)
        return AvailabilityResponse(
            product_id=product_id,
            source=self.source,
            available=available,
            windows=windows,
            checked_at=datetime.now(UTC),
        )

    async def get_price(self, product_id: str, request: PricingRequest) -> PricingResponse:
        self._require("pricing")
        v = MOCK_BY_ID.get(_strip(product_id))
        if v is None or v.netPrice is None:
            raise SupplierSoldOutError("no price", supplier=self.source.value)
        # deterministic "price drift" when travelling on a weekend
        surge = 1.1 if request.travel_date and request.travel_date.weekday() >= 5 else 1.0
        net = round(v.netPrice * surge, 2)
        quote = TSPriceQuote(
            productId=v.productId,
            currency=v.currency,
            netPrice=net,
            taxes=round(net * 0.08, 2),
            priceToken=f"tok-{v.productId}-{request.travel_date or 'flex'}",
        )
        resp = to_pricing_response(quote)
        if request.previous_amount is not None:
            resp.price_changed = Decimal(str(request.previous_amount)) != resp.total_price
        return resp

    async def create_booking(self, request: BookingRequest) -> BookingResponse:
        self._require("booking")
        if request.idempotency_key in self._bookings:
            return self._bookings[request.idempotency_key]
        v = MOCK_BY_ID.get(_strip(request.product_id))
        if v is None:
            raise SupplierBookingError("unknown product", supplier=self.source.value)
        if request.travel_date and request.travel_date.weekday() == 0:
            raise SupplierSoldOutError("sold out for that date", supplier=self.source.value)
        ref = f"TS{abs(hash(request.idempotency_key)) % 10_000_000:07d}"
        resp = BookingResponse(
            source=self.source,
            supplier_booking_id=ref,
            status="CONFIRMED",
            confirmed=True,
            documents=[f"https://voucher.example/{ref}.pdf"],
            total_price=Money(
                amount=request.expected_amount or Decimal(str(v.netPrice or 0)),
                currency=request.currency,
            ),
            supplier_fare_timestamp=datetime.now(UTC),
        )
        self._bookings[request.idempotency_key] = resp
        return resp

    async def get_booking(self, supplier_booking_id: str) -> BookingResponse:
        self._require("booking")
        for resp in self._bookings.values():
            if resp.supplier_booking_id == supplier_booking_id:
                return resp
        raise SupplierBookingError("unknown booking", supplier=self.source.value)

    async def cancel_booking(self, request: CancellationRequest) -> CancellationResponse:
        self._require("cancellation")
        return CancellationResponse(
            source=self.source,
            supplier_booking_id=request.supplier_booking_id,
            cancelled=True,
            refund_status="PENDING",
        )


class TravelShopAdapter(BaseSupplierAdapter):
    """Live adapter — NOT production ready. See README + Section 34 questions."""

    source = SupplierSource.TRAVELSHOP
    capabilities = SupplierCapabilities(search=True, content=True, pricing=True)

    def __init__(self, config: TravelShopConfig | None = None) -> None:
        super().__init__()
        self._cfg = config or TravelShopConfig()

    async def search(self, request: SearchRequest) -> SearchResponse:  # pragma: no cover
        self._require("search")
        raise NotImplementedError(
            "TODO: VERIFY_EXTERNAL_API — TravelShop Search API request/response not confirmed"
        )

    async def get_price(  # pragma: no cover
        self, product_id: str, request: PricingRequest
    ) -> PricingResponse:
        self._require("pricing")
        raise NotImplementedError("TODO: VERIFY_EXTERNAL_API — TravelShop Pricing API not confirmed")


def _strip(product_id: str) -> str:
    return product_id.split(":", 1)[-1]
