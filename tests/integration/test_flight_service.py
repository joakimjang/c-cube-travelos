from __future__ import annotations

from datetime import date, timedelta

import pytest

from backend.flights.service import FlightSearchService
from integrations.base.errors import SupplierPriceChangedError
from integrations.base.models import FlightSearchRequest, SupplierSource

pytestmark = [pytest.mark.integration, pytest.mark.asyncio]


def _req() -> FlightSearchRequest:
    dep = date.today() + timedelta(days=25)
    return FlightSearchRequest(
        origin="ICN", destination="IST", departure_date=dep, return_date=dep + timedelta(days=8)
    )


async def test_flight_search_returns_ranked_offers(mock_registry) -> None:
    svc = FlightSearchService(mock_registry)
    result = await svc.search(_req())
    assert result.offers
    prices = [o.total_price for o in result.offers]
    assert prices == sorted(prices)
    assert all(o.source is SupplierSource.SHAREVALUE for o in result.offers)


async def test_revalidate_raises_when_fare_moves(mock_registry) -> None:
    svc = FlightSearchService(mock_registry)
    result = await svc.search(_req())
    one_stop = next(o for o in result.offers if o.offer_id.endswith("1STOP"))
    with pytest.raises(SupplierPriceChangedError):
        await svc.revalidate(one_stop)


async def test_stale_detection(mock_registry) -> None:
    from datetime import UTC, datetime

    svc = FlightSearchService(mock_registry)
    result = await svc.search(_req())
    offer = result.offers[0]
    assert not svc.is_stale(offer)
    assert svc.is_stale(offer, now=datetime.now(UTC) + timedelta(hours=1))
