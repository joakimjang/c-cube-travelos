"""SearchService — unified product search across suppliers (Section 8).

    normalized request
      -> routing engine picks suppliers (per product type / destination)
      -> adapters called concurrently, each isolated
      -> normalize (adapters already return canonical Product)
      -> deduplicate
      -> rank
      -> apply commercial rules (indicative selling price)
      -> unified SearchResponse

A supplier timing out or erroring is logged and skipped; the response is
marked `partial=True` (Section 24). It never raises for one bad supplier.
"""

from __future__ import annotations

import asyncio
import time
from decimal import Decimal

from backend.core.config import settings as default_settings
from backend.core.logging import bind_supplier_call, get_logger
from backend.pricing.commercial import (
    CommercialRuleEngine,
    PricingContext,
    default_commercial_engine,
)
from backend.suppliers.registry import SupplierRegistry
from backend.suppliers.routing import SourceRoutingEngine, default_routing_engine
from integrations.base.errors import SupplierError
from integrations.base.models import (
    Product,
    ProductType,
    SearchRequest,
    SearchResponse,
    SupplierSource,
)

log = get_logger("search")

_SUPPLIER_TIMEOUT_S = 12.0


class SearchService:
    def __init__(
        self,
        registry: SupplierRegistry,
        routing: SourceRoutingEngine | None = None,
        commercial: CommercialRuleEngine | None = None,
        *,
        enabled_sources: set[SupplierSource] | None = None,
    ) -> None:
        self._registry = registry
        self._routing = routing or default_routing_engine
        self._commercial = commercial or default_commercial_engine
        self._enabled = enabled_sources or default_settings.enabled_sources

    # ------------------------------------------------------------------ #
    def _target_sources(self, request: SearchRequest) -> list[SupplierSource]:
        types = request.product_types or [ProductType.ACTIVITY, ProductType.TOUR]
        ordered: list[SupplierSource] = []
        for pt in types:
            for src in self._routing.resolve(pt, country=request.country, enabled=self._enabled):
                if src in self._registry and src not in ordered:
                    ordered.append(src)
        return ordered

    async def _call_supplier(
        self, source: SupplierSource, request: SearchRequest
    ) -> tuple[SupplierSource, list[Product], str | None]:
        adapter = self._registry.require(source)
        if not adapter.capabilities.supports("search"):
            return source, [], "capability_missing"
        started = time.perf_counter()
        try:
            resp = await asyncio.wait_for(adapter.search(request), timeout=_SUPPLIER_TIMEOUT_S)
            latency = (time.perf_counter() - started) * 1000
            bind_supplier_call(
                supplier=source.value, endpoint="search", status="ok", latency_ms=latency
            )
            return source, list(resp.products), None
        except TimeoutError:
            latency = (time.perf_counter() - started) * 1000
            bind_supplier_call(
                supplier=source.value,
                endpoint="search",
                status="timeout",
                latency_ms=latency,
                error_code="supplier_timeout",
            )
            log.warning("supplier_search_timeout", supplier=source.value)
            return source, [], "timeout"
        except SupplierError as exc:
            latency = (time.perf_counter() - started) * 1000
            bind_supplier_call(
                supplier=source.value,
                endpoint="search",
                status="error",
                latency_ms=latency,
                error_code=exc.code,
            )
            log.warning("supplier_search_failed", supplier=source.value, error_code=exc.code)
            return source, [], exc.code

    # ------------------------------------------------------------------ #
    async def search(self, request: SearchRequest) -> SearchResponse:
        sources = self._target_sources(request)
        if not sources:
            return SearchResponse(products=[], total=0, diagnostics={"reason": "no_enabled_supplier"})

        results = await asyncio.gather(*(self._call_supplier(s, request) for s in sources))

        products: list[Product] = []
        diagnostics: dict[str, object] = {}
        partial = False
        for source, items, err in results:
            diagnostics[source.value] = {"count": len(items), "error": err}
            if err:
                partial = True
            products.extend(items)

        products = self._deduplicate(products)
        products = self._apply_commercial(products, request)
        products = self._rank(products, request)
        products = products[: request.limit]

        return SearchResponse(
            products=products,
            total=len(products),
            partial=partial,
            diagnostics=diagnostics,
        )

    # ------------------------------------------------------------------ #
    @staticmethod
    def _deduplicate(products: list[Product]) -> list[Product]:
        """Collapse the same real-world product offered via multiple sources.

        Key: (normalized title, city, product_type). Keep the cheapest
        `selling_price` (falls back to first seen). Routing already prevents
        most dupes; this is the safety net (Section 6).
        """
        best: dict[tuple[str, str, str], Product] = {}
        for p in products:
            key = (
                " ".join(p.title.lower().split()),
                (p.city or p.country or "").lower(),
                p.product_type.value,
            )
            incumbent = best.get(key)
            if incumbent is None:
                best[key] = p
                continue
            if _price_of(p) < _price_of(incumbent):
                best[key] = p
        return list(best.values())

    def _apply_commercial(self, products: list[Product], request: SearchRequest) -> list[Product]:
        for p in products:
            if p.base_price is None:
                continue
            breakdown = self._commercial.compute(
                supplier_price=Decimal(p.base_price),
                currency=p.currency,
                ctx=PricingContext(source=p.source, product_type=p.product_type),
            )
            p.selling_price = breakdown.customer_price
            p.commission = breakdown.commission
            p.metadata["commercial"] = breakdown.as_dict()
        return products

    @staticmethod
    def _rank(products: list[Product], request: SearchRequest) -> list[Product]:
        """Deterministic pre-rank. AI re-ranking happens later in the AI engine.

        Score = interest keyword overlap - budget penalty.
        """
        interests = {i.lower() for i in request.interests}

        def score(p: Product) -> float:
            hay = f"{p.title} {p.description or ''} {' '.join(p.metadata.get('tags', []))}".lower()
            overlap = sum(1 for i in interests if i in hay)
            price = float(_price_of(p))
            penalty = 0.0
            if request.budget_max is not None and price > float(request.budget_max):
                penalty = (price - float(request.budget_max)) / max(float(request.budget_max), 1.0)
            return overlap - penalty

        return sorted(products, key=score, reverse=True)


def _price_of(p: Product) -> Decimal:
    if p.selling_price is not None:
        return Decimal(p.selling_price)
    if p.base_price is not None:
        return Decimal(p.base_price)
    return Decimal("Infinity")
