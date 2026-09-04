"""Contract suite for air adapters (spec Section 7 / 23)."""

from __future__ import annotations

from datetime import date, timedelta

import pytest

from integrations.base.errors import (
    SupplierBookingError,
    SupplierNotSupportedError,
    SupplierPriceChangedError,
)
from integrations.base.models import (
    BookingRequest,
    CabinClass,
    FlightSearchRequest,
    Passenger,
    SearchRequest,
    TripType,
)
from integrations.sharevalue.adapter import ShareValueAirMockAdapter

pytestmark = [pytest.mark.contract, pytest.mark.asyncio]


@pytest.fixture
def air() -> ShareValueAirMockAdapter:
    return ShareValueAirMockAdapter()


def _req() -> FlightSearchRequest:
    dep = date.today() + timedelta(days=30)
    return FlightSearchRequest(
        origin="ICN",
        destination="IST",
        departure_date=dep,
        return_date=dep + timedelta(days=8),
        adults=1,
        cabin=CabinClass.ECONOMY,
        trip_type=TripType.ROUND_TRIP,
    )


async def test_generic_product_search_is_unsupported(air: ShareValueAirMockAdapter) -> None:
    with pytest.raises(SupplierNotSupportedError):
        await air.search(SearchRequest(query="hotels"))


async def test_search_returns_offers_with_safeguards(air: ShareValueAirMockAdapter) -> None:
    offers = await air.search_flights(_req())
    assert offers
    for o in offers:
        assert o.fare_timestamp is not None
        assert o.total_price > 0
        assert o.segments
        assert o.validating_carrier


async def test_reprice_returns_fresh_timestamp(air: ShareValueAirMockAdapter) -> None:
    offers = await air.search_flights(_req())
    target = offers[0]
    fresh = await air.reprice_flight(target)
    assert fresh.fare_timestamp >= target.fare_timestamp


async def test_booking_requires_passengers(air: ShareValueAirMockAdapter) -> None:
    offers = await air.search_flights(_req())
    with pytest.raises(SupplierBookingError):
        await air.create_flight_booking(
            offers[0],
            BookingRequest(
                product_id=offers[0].offer_id,
                source=air.source,
                idempotency_key="air-1",
                passengers=[],
            ),
        )


async def test_price_change_blocks_ticketing(air: ShareValueAirMockAdapter) -> None:
    offers = await air.search_flights(_req())
    one_stop = next(o for o in offers if o.offer_id.endswith("1STOP"))
    await air.reprice_flight(one_stop)  # this fare drifts on revalidation
    with pytest.raises(SupplierPriceChangedError):
        await air.create_flight_booking(
            one_stop,
            BookingRequest(
                product_id=one_stop.offer_id,
                source=air.source,
                idempotency_key="air-2",
                expected_amount=one_stop.total_price,
                passengers=[Passenger(first_name="A", last_name="B", is_lead=True)],
            ),
        )


async def test_duplicate_pnr_prevention(air: ShareValueAirMockAdapter) -> None:
    offers = await air.search_flights(_req())
    direct = next(o for o in offers if o.offer_id.endswith("DIRECT"))
    req = BookingRequest(
        product_id=direct.offer_id,
        source=air.source,
        idempotency_key="air-dup",
        expected_amount=direct.total_price,
        passengers=[Passenger(first_name="A", last_name="B", is_lead=True)],
    )
    a = await air.create_flight_booking(direct, req)
    b = await air.create_flight_booking(direct, req)
    assert a.supplier_booking_id == b.supplier_booking_id
