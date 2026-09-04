from __future__ import annotations

from datetime import date

import pytest

from integrations.base.models import ProductType, SupplierSource
from integrations.myrealtrip.fixtures import MOCK_OFFERS as MRT_OFFERS
from integrations.myrealtrip.mapper import to_product as mrt_to_product
from integrations.sharevalue.fixtures import build_offers
from integrations.sharevalue.mapper import to_offer
from integrations.travelshop.fixtures import MOCK_PRODUCTS as TS_PRODUCTS
from integrations.travelshop.mapper import to_product as ts_to_product

pytestmark = pytest.mark.unit


def test_travelshop_product_is_canonical() -> None:
    p = ts_to_product(TS_PRODUCTS[0])
    assert p.source is SupplierSource.TRAVELSHOP
    assert p.id.startswith("travelshop:")
    assert p.product_type in set(ProductType)
    assert p.base_price is not None


def test_travelshop_product_carries_structure() -> None:
    """The enriched Hagia Sophia fixture exercises the A1 model additions."""
    p = next(
        ts_to_product(v) for v in TS_PRODUCTS if v.productId == "TS-IST-001"
    )
    assert p.route and p.route[0].role == "start" and p.route[-1].role == "end"
    assert p.pickup and p.pickup.time == "08:45"
    assert p.itinerary and p.itinerary[0].blocks
    assert p.attributes["guiding_method"] == "Fully guided"
    assert {g.kind for g in p.inclusion_groups} >= {"guide", "entrance"}
    assert p.reviews and p.reviews.rating == 4.8 and "Google" in p.reviews.sources
    assert p.cancellation_policy and p.cancellation_policy.free_until_days_before == 1
    assert p.deposit_policy and "25%" in p.deposit_policy
    assert p.instant_confirmation is True
    assert p.service_type is not None


def test_myrealtrip_product_marks_korea_and_commission() -> None:
    offer = next(o for o in MRT_OFFERS if o.category == "tour")
    p = mrt_to_product(offer)
    assert p.country == "KR"
    assert p.currency == "KRW"
    assert p.commission is not None and p.commission > 0
    assert "deep_link" in p.metadata


def test_myrealtrip_pricing_basis_from_title() -> None:
    from integrations.base.models import PricingBasis
    from integrations.myrealtrip.mapper import _pricing_basis

    assert _pricing_basis("[차량당가격] 발리 프라이빗 택시투어") is PricingBasis.PER_VEHICLE
    assert _pricing_basis("발리 남부 원데이 투어") is PricingBasis.PER_PERSON
    # every mock offer maps to a valid basis
    for o in MRT_OFFERS:
        assert mrt_to_product(o).pricing_basis in set(PricingBasis)


def test_sharevalue_offer_has_fare_timestamp_and_deadline() -> None:
    raw = build_offers("ICN", "IST", date(2026, 10, 1), date(2026, 10, 9))
    offer = to_offer(raw[0], supports_ticketing=True)
    assert offer.source is SupplierSource.SHAREVALUE
    assert offer.fare_timestamp is not None
    assert offer.ticketing_deadline is not None
    assert offer.segments and offer.segments[0].duration_minutes
    assert offer.booking_capabilities and offer.booking_capabilities.can_ticket
