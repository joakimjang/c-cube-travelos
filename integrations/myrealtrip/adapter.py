"""MyRealTrip adapter.

Booking capability is deliberately **off** until the partner model is confirmed
(spec §2.2). Products carry a `deep_link` in metadata so a channel can hand the
customer off to MyRealTrip for the actual transaction.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

from integrations.base import (
    AvailabilityRequest,
    AvailabilityResponse,
    BaseSupplierAdapter,
    PricingRequest,
    PricingResponse,
    Product,
    SearchRequest,
    SearchResponse,
    SupplierCapabilities,
)
from integrations.base.errors import SupplierSoldOutError
from integrations.base.models import AvailabilityWindow, Money, SupplierSource
from integrations.myrealtrip.config import MyRealTripConfig
from integrations.myrealtrip.fixtures import MOCK_BY_ID, MOCK_OFFERS
from integrations.myrealtrip.mapper import to_pricing_response, to_product
from integrations.myrealtrip.models import MRTPrice

_CAPS = SupplierCapabilities(
    search=True,
    content=True,
    availability=True,
    pricing=True,
    booking=False,  # deep-link only until confirmed (spec §2.2 / §34)
    cancellation=False,
    modification=False,
    refund=False,
    webhook=False,
)


class MyRealTripMockAdapter(BaseSupplierAdapter):
    source = SupplierSource.MYREALTRIP
    capabilities = _CAPS

    async def search(self, request: SearchRequest) -> SearchResponse:
        self._require("search")
        # MyRealTrip supplies KOREA inventory only. If the request names a
        # non-Korea geography, return nothing rather than leaking Korea products
        # into, say, an Istanbul trip.
        geo = " ".join(filter(None, [request.destination, request.city, request.country])).lower()
        korea_terms = {
            "kr", "kor", "korea", "south korea", "seoul", "busan", "jeju",
            "한국", "서울", "부산", "제주",
        }
        if geo and not any(t in geo for t in korea_terms):
            return SearchResponse(products=[], source=self.source, total=0)

        needle = f"{request.query or ''} {geo}".lower().strip()
        matches: list[Product] = []
        for v in MOCK_OFFERS:
            hay = f"{v.title} {v.description or ''} {v.region}".lower()
            if not needle or any(tok in hay for tok in needle.split()):
                matches.append(to_product(v))
        if not matches and not request.query:
            matches = [to_product(v) for v in MOCK_OFFERS]
        if request.product_types:
            matches = [p for p in matches if p.product_type in set(request.product_types)]
        return SearchResponse(
            products=matches[: request.limit], source=self.source, total=len(matches)
        )

    async def get_product(self, product_id: str) -> Product:
        self._require("content")
        v = MOCK_BY_ID.get(_strip(product_id))
        if v is None:
            raise SupplierSoldOutError("unknown offer", supplier=self.source.value)
        return to_product(v)

    async def get_availability(
        self, product_id: str, request: AvailabilityRequest
    ) -> AvailabilityResponse:
        self._require("availability")
        v = MOCK_BY_ID.get(_strip(product_id))
        windows: list[AvailabilityWindow] = []
        if v is not None:
            day = request.start_date
            end = request.end_date or request.start_date
            while day <= end:
                windows.append(
                    AvailabilityWindow(
                        date=day,
                        slots=10,
                        price=Money(amount=Decimal(v.price), currency=v.currency),
                    )
                )
                day += timedelta(days=1)
        return AvailabilityResponse(
            product_id=product_id,
            source=self.source,
            available=v is not None,
            windows=windows,
            checked_at=datetime.now(UTC),
        )

    async def get_price(self, product_id: str, request: PricingRequest) -> PricingResponse:
        self._require("pricing")
        v = MOCK_BY_ID.get(_strip(product_id))
        if v is None:
            raise SupplierSoldOutError("no price", supplier=self.source.value)
        quote = MRTPrice(
            offerId=v.offerId,
            price=v.price,
            currency=v.currency,
            priceValidUntil=(datetime.now(UTC) + timedelta(minutes=30)).isoformat(),
        )
        resp = to_pricing_response(quote)
        if request.previous_amount is not None:
            resp.price_changed = Decimal(str(request.previous_amount)) != resp.total_price
        return resp


class MyRealTripAdapter(BaseSupplierAdapter):
    """Live adapter skeleton — see README + Section 34 questions."""

    source = SupplierSource.MYREALTRIP
    capabilities = SupplierCapabilities(search=True, content=True, pricing=True)

    def __init__(self, config: MyRealTripConfig | None = None) -> None:
        super().__init__()
        self._cfg = config or MyRealTripConfig()

    async def search(self, request: SearchRequest) -> SearchResponse:  # pragma: no cover
        self._require("search")
        raise NotImplementedError(
            "TODO: VERIFY_EXTERNAL_API — MyRealTrip Partner Search API not confirmed"
        )


def _strip(product_id: str) -> str:
    return product_id.split(":", 1)[-1]
