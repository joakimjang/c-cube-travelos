from __future__ import annotations

import pytest

from backend.search.service import SearchService
from integrations.base import BaseSupplierAdapter, SupplierCapabilities
from integrations.base.errors import SupplierUnavailableError
from integrations.base.models import ProductType, SearchRequest, SearchResponse, SupplierSource

pytestmark = [pytest.mark.integration, pytest.mark.asyncio]

_ALL = {
    SupplierSource.TRAVELSHOP,
    SupplierSource.MYREALTRIP,
    SupplierSource.SHAREVALUE,
    SupplierSource.CCUBE_INTERNAL,
}


async def test_global_activity_search_hits_travelshop(mock_registry) -> None:
    svc = SearchService(mock_registry, enabled_sources=_ALL)
    resp = await svc.search(
        SearchRequest(
            destination="Istanbul",
            country="TR",
            product_types=[ProductType.TOUR, ProductType.ACTIVITY, ProductType.EXPERIENCE],
            interests=["culture", "food", "history"],
        )
    )
    assert resp.total > 0
    assert not resp.partial
    assert all(p.selling_price is not None for p in resp.products if p.base_price is not None)
    assert any(p.source is SupplierSource.TRAVELSHOP for p in resp.products)


async def test_korea_search_prefers_myrealtrip(mock_registry) -> None:
    svc = SearchService(mock_registry, enabled_sources=_ALL)
    resp = await svc.search(
        SearchRequest(destination="Seoul", country="KR", product_types=[ProductType.ACTIVITY])
    )
    assert resp.products
    assert resp.products[0].source is SupplierSource.MYREALTRIP


async def test_supplier_failure_is_isolated(mock_registry) -> None:
    class BoomAdapter(BaseSupplierAdapter):
        source = SupplierSource.TRAVELSHOP
        capabilities = SupplierCapabilities(search=True)

        async def search(self, request: SearchRequest) -> SearchResponse:
            raise SupplierUnavailableError("down for maintenance", supplier="travelshop")

    mock_registry.register(BoomAdapter())
    svc = SearchService(mock_registry, enabled_sources=_ALL)

    resp = await svc.search(
        SearchRequest(destination="Istanbul", country="TR", product_types=[ProductType.TOUR])
    )
    # travelshop blew up but the call still returns, marked partial
    assert resp.partial is True
    assert resp.diagnostics["travelshop"]["error"] == "supplier_unavailable"


async def test_commercial_layer_applied_to_results(mock_registry) -> None:
    svc = SearchService(mock_registry, enabled_sources=_ALL)
    resp = await svc.search(
        SearchRequest(destination="Rome", country="IT", product_types=[ProductType.TOUR])
    )
    product = next(p for p in resp.products if p.base_price is not None)
    assert product.selling_price > product.base_price
    assert "commercial" in product.metadata
