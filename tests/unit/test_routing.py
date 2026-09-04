from __future__ import annotations

import pytest

from backend.suppliers.routing import RoutingRule, SourceRoutingEngine
from integrations.base.models import ProductType, SupplierSource

pytestmark = pytest.mark.unit


def test_flight_routes_to_sharevalue_first() -> None:
    engine = SourceRoutingEngine()
    order = engine.resolve(ProductType.FLIGHT)
    assert order[0] is SupplierSource.SHAREVALUE


def test_korea_activity_prefers_myrealtrip() -> None:
    engine = SourceRoutingEngine()
    order = engine.resolve(ProductType.ACTIVITY, country="KR")
    assert order[0] is SupplierSource.MYREALTRIP


def test_global_activity_prefers_travelshop() -> None:
    engine = SourceRoutingEngine()
    order = engine.resolve(ProductType.ACTIVITY, country="TR")
    assert order[0] is SupplierSource.TRAVELSHOP


def test_enabled_filter_applied() -> None:
    engine = SourceRoutingEngine()
    order = engine.resolve(
        ProductType.ACTIVITY, country="TR", enabled={SupplierSource.MYREALTRIP}
    )
    assert order == [SupplierSource.MYREALTRIP]


def test_rules_are_overridable() -> None:
    engine = SourceRoutingEngine()
    engine.upsert(RoutingRule("GLOBAL_ACTIVITY", SupplierSource.MYREALTRIP))
    order = engine.resolve(ProductType.TOUR, country="FR")
    assert order[0] is SupplierSource.MYREALTRIP
