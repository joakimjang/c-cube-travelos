"""Contract suite every *product* supplier adapter must pass (spec Section 23).

Runs against the mock adapters. The same suite is the acceptance gate for a
live adapter before its feature flag may be turned on in production.
"""

from __future__ import annotations

from datetime import date, timedelta

import pytest

from integrations.base import SupplierAdapter
from integrations.base.errors import SupplierError, SupplierNotSupportedError
from integrations.base.models import (
    AvailabilityRequest,
    BookingRequest,
    PricingRequest,
    Product,
    SearchRequest,
)
from integrations.myrealtrip.adapter import MyRealTripMockAdapter
from integrations.travelshop.adapter import TravelShopMockAdapter

pytestmark = [pytest.mark.contract, pytest.mark.asyncio]

_ADAPTERS = {
    "travelshop": TravelShopMockAdapter,
    "myrealtrip": MyRealTripMockAdapter,
}


@pytest.fixture(params=_ADAPTERS.values(), ids=list(_ADAPTERS))
def adapter(request) -> SupplierAdapter:
    return request.param()


async def _any_product(adapter: SupplierAdapter) -> Product:
    resp = await adapter.search(SearchRequest(limit=5))
    assert resp.products, "adapter returned no seed products"
    return resp.products[0]


async def test_declares_capabilities(adapter: SupplierAdapter) -> None:
    caps = adapter.capabilities
    assert caps.search is True  # every product adapter must at least search
    assert isinstance(caps.model_dump(), dict)


async def test_search_returns_canonical_products(adapter: SupplierAdapter) -> None:
    resp = await adapter.search(SearchRequest(query="city tour", limit=10))
    assert resp.source == adapter.source
    for p in resp.products:
        assert isinstance(p, Product)
        assert p.source == adapter.source
        assert p.id.startswith(f"{adapter.source.value}:")
        assert p.title


async def test_get_product_roundtrip(adapter: SupplierAdapter) -> None:
    seed = await _any_product(adapter)
    fetched = await adapter.get_product(seed.id)
    assert fetched.id == seed.id


async def test_price_shape(adapter: SupplierAdapter) -> None:
    if not adapter.capabilities.supports("pricing"):
        pytest.skip("no pricing capability")
    seed = await _any_product(adapter)
    price = await adapter.get_price(seed.id, PricingRequest(travellers=2))
    assert price.total_price >= price.base_price
    assert price.currency
    assert price.quoted_at is not None


async def test_price_change_is_detected(adapter: SupplierAdapter) -> None:
    if not adapter.capabilities.supports("pricing"):
        pytest.skip("no pricing capability")
    seed = await _any_product(adapter)
    fresh = await adapter.get_price(seed.id, PricingRequest())
    bumped = await adapter.get_price(
        seed.id, PricingRequest(previous_amount=fresh.total_price + 1)
    )
    assert bumped.price_changed is True


async def test_availability_shape(adapter: SupplierAdapter) -> None:
    if not adapter.capabilities.supports("availability"):
        pytest.skip("no availability capability")
    seed = await _any_product(adapter)
    start = date.today() + timedelta(days=10)
    resp = await adapter.get_availability(
        seed.id, AvailabilityRequest(start_date=start, end_date=start + timedelta(days=2))
    )
    assert resp.product_id
    assert resp.checked_at is not None


async def test_unknown_product_raises_supplier_error(adapter: SupplierAdapter) -> None:
    with pytest.raises(SupplierError):
        await adapter.get_product(f"{adapter.source.value}:does-not-exist")


async def test_capability_gating(adapter: SupplierAdapter) -> None:
    if adapter.capabilities.supports("booking"):
        pytest.skip("adapter supports booking")
    seed = await _any_product(adapter)
    with pytest.raises(SupplierNotSupportedError):
        await adapter.create_booking(
            BookingRequest(product_id=seed.id, source=adapter.source, idempotency_key="k1")
        )


async def test_duplicate_booking_prevention(adapter: SupplierAdapter) -> None:
    if not adapter.capabilities.supports("booking"):
        pytest.skip("no booking capability")
    seed = await _any_product(adapter)
    travel_date = date.today() + timedelta(days=20)
    if travel_date.weekday() == 0:  # TravelShop mock is "sold out" on Mondays
        travel_date += timedelta(days=1)
    req = BookingRequest(
        product_id=seed.id,
        source=adapter.source,
        idempotency_key="dup-key-42",
        travel_date=travel_date,
    )
    first = await adapter.create_booking(req)
    second = await adapter.create_booking(req)
    assert first.supplier_booking_id == second.supplier_booking_id
