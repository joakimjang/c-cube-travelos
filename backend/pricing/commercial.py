"""Commercial layer (Section 10).

    supplier_price + markup + service_fee + tax + payment_fee - discount
        = customer_price
    customer_price - supplier_price - payment_fee = net_revenue  (approx)

Rules are configurable per supplier / product / product_type / customer_type /
channel / corporate client / promotion / date range. Here we seed a default
rule and a simple matcher; the rule store moves to the DB/admin panel later.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from integrations.base.models import ProductType, SupplierSource

_CENTS = Decimal("0.01")


def _q(value: Decimal) -> Decimal:
    return value.quantize(_CENTS, rounding=ROUND_HALF_UP)


@dataclass
class CommercialRule:
    name: str = "default"
    # --- matcher (all set fields must match) ---
    source: SupplierSource | None = None
    product_type: ProductType | None = None
    customer_type: str | None = None
    channel: str | None = None
    corporate_client_id: str | None = None
    promotion_code: str | None = None
    valid_from: date | None = None
    valid_to: date | None = None
    # --- effect ---
    markup_pct: Decimal = Decimal("12")
    markup_flat: Decimal = Decimal("0")
    service_fee: Decimal = Decimal("0")
    discount_pct: Decimal = Decimal("0")
    discount_flat: Decimal = Decimal("0")
    payment_fee_pct: Decimal = Decimal("0")
    priority: int = 100

    def matches(self, ctx: PricingContext) -> bool:
        checks = [
            (self.source, ctx.source),
            (self.product_type, ctx.product_type),
            (self.customer_type, ctx.customer_type),
            (self.channel, ctx.channel),
            (self.corporate_client_id, ctx.corporate_client_id),
            (self.promotion_code, ctx.promotion_code),
        ]
        if any(expected is not None and expected != actual for expected, actual in checks):
            return False
        if self.valid_from and ctx.travel_date and ctx.travel_date < self.valid_from:
            return False
        if self.valid_to and ctx.travel_date and ctx.travel_date > self.valid_to:  # noqa: SIM103
            return False
        return True


@dataclass
class PricingContext:
    source: SupplierSource
    product_type: ProductType
    channel: str = "companion"
    customer_type: str = "b2c"
    corporate_client_id: str | None = None
    promotion_code: str | None = None
    travel_date: date | None = None


@dataclass
class CommercialBreakdown:
    currency: str
    supplier_price: Decimal
    markup: Decimal
    service_fee: Decimal
    discount: Decimal
    tax: Decimal
    payment_fee: Decimal
    commission: Decimal
    customer_price: Decimal
    net_revenue: Decimal
    gross_margin: Decimal
    rule_applied: str

    def as_dict(self) -> dict[str, str]:
        return {k: str(v) for k, v in self.__dict__.items()}


class CommercialRuleEngine:
    def __init__(self, rules: list[CommercialRule] | None = None) -> None:
        self._rules = rules or [CommercialRule()]

    def add(self, rule: CommercialRule) -> None:
        self._rules.append(rule)

    def all_rules(self) -> list[CommercialRule]:
        return list(self._rules)

    def select(self, ctx: PricingContext) -> CommercialRule:
        candidates = [r for r in self._rules if r.matches(ctx)]
        if not candidates:
            return CommercialRule()
        # most specific wins: lowest priority number, then most matcher fields set
        return min(candidates, key=lambda r: (r.priority, -_specificity(r)))

    def compute(
        self,
        *,
        supplier_price: Decimal,
        currency: str,
        ctx: PricingContext,
        supplier_commission: Decimal = Decimal("0"),
        tax: Decimal = Decimal("0"),
    ) -> CommercialBreakdown:
        rule = self.select(ctx)
        base = Decimal(supplier_price)

        markup = _q(base * rule.markup_pct / Decimal("100") + rule.markup_flat)
        service_fee = _q(rule.service_fee)
        discount = _q(base * rule.discount_pct / Decimal("100") + rule.discount_flat)

        pre_payment = base + markup + service_fee + Decimal(tax) - discount
        payment_fee = _q(pre_payment * rule.payment_fee_pct / Decimal("100"))
        customer_price = _q(pre_payment + payment_fee)

        net_revenue = _q(customer_price - base - payment_fee - Decimal(tax))
        gross_margin = _q(net_revenue + Decimal(supplier_commission))

        return CommercialBreakdown(
            currency=currency,
            supplier_price=_q(base),
            markup=markup,
            service_fee=service_fee,
            discount=discount,
            tax=_q(Decimal(tax)),
            payment_fee=payment_fee,
            commission=_q(Decimal(supplier_commission)),
            customer_price=customer_price,
            net_revenue=net_revenue,
            gross_margin=gross_margin,
            rule_applied=rule.name,
        )


def _specificity(rule: CommercialRule) -> int:
    fields = (
        rule.source,
        rule.product_type,
        rule.customer_type,
        rule.channel,
        rule.corporate_client_id,
        rule.promotion_code,
        rule.valid_from,
        rule.valid_to,
    )
    return sum(1 for f in fields if f is not None)


default_commercial_engine = CommercialRuleEngine()
