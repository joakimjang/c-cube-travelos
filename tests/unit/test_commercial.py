from __future__ import annotations

from decimal import Decimal

import pytest

from backend.pricing.commercial import CommercialRule, CommercialRuleEngine, PricingContext
from integrations.base.models import ProductType, SupplierSource

pytestmark = pytest.mark.unit


def _ctx(**kw) -> PricingContext:
    base = {"source": SupplierSource.TRAVELSHOP, "product_type": ProductType.ACTIVITY}
    base.update(kw)
    return PricingContext(**base)


def test_default_markup_formula() -> None:
    engine = CommercialRuleEngine([CommercialRule(markup_pct=Decimal("12"), service_fee=Decimal("5"))])
    b = engine.compute(supplier_price=Decimal("100"), currency="USD", ctx=_ctx())

    # 100 + 12 markup + 5 service fee - 0 discount = 117
    assert b.customer_price == Decimal("117.00")
    assert b.markup == Decimal("12.00")
    assert b.service_fee == Decimal("5.00")
    assert b.net_revenue == Decimal("17.00")


def test_discount_and_payment_fee() -> None:
    engine = CommercialRuleEngine(
        [CommercialRule(markup_pct=Decimal("10"), discount_flat=Decimal("8"), payment_fee_pct=Decimal("2"))]
    )
    b = engine.compute(supplier_price=Decimal("200"), currency="USD", ctx=_ctx())
    # 200 + 20 - 8 = 212 ; payment fee 2% of 212 = 4.24 ; customer 216.24
    assert b.customer_price == Decimal("216.24")
    assert b.payment_fee == Decimal("4.24")
    assert b.net_revenue == Decimal("200") - Decimal("200") + Decimal("212.00") - Decimal("200")  # 12
    assert b.net_revenue == Decimal("12.00")


def test_most_specific_rule_wins() -> None:
    generic = CommercialRule(name="generic", markup_pct=Decimal("12"), priority=100)
    promo = CommercialRule(
        name="summer",
        source=SupplierSource.TRAVELSHOP,
        promotion_code="SUMMER",
        markup_pct=Decimal("5"),
        priority=100,
    )
    engine = CommercialRuleEngine([generic, promo])

    plain = engine.compute(supplier_price=Decimal("100"), currency="USD", ctx=_ctx())
    assert plain.rule_applied == "generic"

    with_promo = engine.compute(
        supplier_price=Decimal("100"),
        currency="USD",
        ctx=_ctx(promotion_code="SUMMER"),
    )
    assert with_promo.rule_applied == "summer"
    assert with_promo.markup == Decimal("5.00")


def test_commission_feeds_gross_margin_only() -> None:
    engine = CommercialRuleEngine([CommercialRule(markup_pct=Decimal("0"))])
    b = engine.compute(
        supplier_price=Decimal("100"),
        currency="USD",
        ctx=_ctx(),
        supplier_commission=Decimal("9"),
    )
    assert b.customer_price == Decimal("100.00")
    assert b.net_revenue == Decimal("0.00")
    assert b.gross_margin == Decimal("9.00")
