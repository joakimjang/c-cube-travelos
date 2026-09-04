"""Source Routing Engine (Section 6).

Decides which suppliers to hit for a given product category and in what order.
Priorities are *data*, seeded here as defaults and overridable from the
`supplier_integrations` table / admin panel. Never hard-code this in a frontend.
"""

from __future__ import annotations

from dataclasses import dataclass

from integrations.base.models import ProductType, SupplierSource


@dataclass(frozen=True)
class RoutingRule:
    category: str
    primary: SupplierSource
    secondary: tuple[SupplierSource, ...] = ()

    def ordered(self) -> list[SupplierSource]:
        return [self.primary, *self.secondary]


# Section 6 seed. `category` is a routing bucket, not necessarily a ProductType.
DEFAULT_RULES: list[RoutingRule] = [
    RoutingRule("FLIGHT", SupplierSource.SHAREVALUE, (SupplierSource.MYREALTRIP,)),
    RoutingRule("KOREA_ACTIVITY", SupplierSource.MYREALTRIP, (SupplierSource.TRAVELSHOP,)),
    RoutingRule("GLOBAL_ACTIVITY", SupplierSource.TRAVELSHOP, (SupplierSource.MYREALTRIP,)),
    RoutingRule("INBOUND_KOREA_DMC", SupplierSource.CCUBE_INTERNAL, (SupplierSource.MYREALTRIP,)),
    RoutingRule("HOTEL", SupplierSource.TRAVELSHOP, (SupplierSource.MYREALTRIP,)),
    RoutingRule("TRANSFER", SupplierSource.TRAVELSHOP, ()),
]

_KOREA = {"KR", "KOR", "SOUTH KOREA", "KOREA", "대한민국", "한국"}


class SourceRoutingEngine:
    def __init__(self, rules: list[RoutingRule] | None = None) -> None:
        self._rules = {r.category: r for r in (rules or DEFAULT_RULES)}

    def upsert(self, rule: RoutingRule) -> None:
        self._rules[rule.category] = rule

    def rule(self, category: str) -> RoutingRule | None:
        return self._rules.get(category)

    def all_rules(self) -> list[RoutingRule]:
        return sorted(self._rules.values(), key=lambda r: r.category)

    def category_for(self, product_type: ProductType, country: str | None) -> str:
        is_korea = bool(country and country.strip().upper() in _KOREA)
        if product_type is ProductType.FLIGHT:
            return "FLIGHT"
        if product_type in (ProductType.HOTEL, ProductType.TRANSFER):
            return product_type.value
        if product_type is ProductType.DMC_SERVICE:
            return "INBOUND_KOREA_DMC"
        if product_type in (ProductType.ACTIVITY, ProductType.TOUR, ProductType.EXPERIENCE):
            return "KOREA_ACTIVITY" if is_korea else "GLOBAL_ACTIVITY"
        return "GLOBAL_ACTIVITY"

    def resolve(
        self,
        product_type: ProductType,
        *,
        country: str | None = None,
        enabled: set[SupplierSource] | None = None,
    ) -> list[SupplierSource]:
        """Ordered supplier list for this request, filtered to enabled sources."""
        category = self.category_for(product_type, country)
        rule = self._rules.get(category)
        ordered = rule.ordered() if rule else list(SupplierSource)
        if enabled is not None:
            ordered = [s for s in ordered if s in enabled]
        return list(dict.fromkeys(ordered))  # de-dup, preserve order


default_routing_engine = SourceRoutingEngine()
