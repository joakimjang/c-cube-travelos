"""FlightSearchService (Section 7 / 8).

Flight is its own domain. ShareValue is the first-class air backend; MyRealTrip
air is an optional secondary source (added only after contractual scope is
confirmed — for now its adapter declares no flight capability).

Safeguards enforced:
  * every `FlightOffer` carries `fare_timestamp` and (where given) a
    `ticketing_deadline`
  * `revalidate()` must be called before payment/ticketing — a stale fare is
    never treated as confirmed
"""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from typing import cast

from backend.core.logging import bind_supplier_call, get_logger
from backend.suppliers.registry import SupplierRegistry
from backend.suppliers.routing import SourceRoutingEngine, default_routing_engine
from integrations.base.air_adapter import AirSupplierAdapter
from integrations.base.errors import SupplierError, SupplierPriceChangedError
from integrations.base.models import (
    FlightOffer,
    FlightSearchRequest,
    ProductType,
    SupplierSource,
)

log = get_logger("flights")

_FLIGHT_TIMEOUT_S = 15.0
#: a fare older than this must be revalidated before any money moves
FARE_MAX_AGE_SECONDS = 20 * 60


@dataclass
class FlightSearchResult:
    offers: list[FlightOffer]
    partial: bool
    diagnostics: dict[str, object]


class FlightSearchService:
    def __init__(
        self,
        registry: SupplierRegistry,
        routing: SourceRoutingEngine | None = None,
    ) -> None:
        self._registry = registry
        self._routing = routing or default_routing_engine

    def _sources(self) -> list[SupplierSource]:
        out: list[SupplierSource] = []
        for s in self._routing.resolve(ProductType.FLIGHT):
            if s not in self._registry:
                continue
            adapter = self._registry.require(s)
            # only true air adapters (structural check via runtime_checkable Protocol)
            if isinstance(adapter, AirSupplierAdapter) and adapter.capabilities.supports("search"):
                out.append(s)
        return out

    async def _call(
        self, source: SupplierSource, request: FlightSearchRequest
    ) -> tuple[SupplierSource, list[FlightOffer], str | None]:
        adapter = cast(AirSupplierAdapter, self._registry.require(source))
        started = time.perf_counter()
        try:
            offers = await asyncio.wait_for(
                adapter.search_flights(request), timeout=_FLIGHT_TIMEOUT_S
            )
            bind_supplier_call(
                supplier=source.value,
                endpoint="flight_search",
                status="ok",
                latency_ms=(time.perf_counter() - started) * 1000,
            )
            return source, list(offers), None
        except (TimeoutError, SupplierError) as exc:
            code = getattr(exc, "code", "supplier_timeout")
            bind_supplier_call(
                supplier=source.value,
                endpoint="flight_search",
                status="error",
                latency_ms=(time.perf_counter() - started) * 1000,
                error_code=code,
            )
            log.warning("flight_search_failed", supplier=source.value, error_code=code)
            return source, [], code

    async def search(self, request: FlightSearchRequest) -> FlightSearchResult:
        sources = self._sources()
        if not sources:
            return FlightSearchResult([], False, {"reason": "no_air_supplier_enabled"})

        results = await asyncio.gather(*(self._call(s, request) for s in sources))
        offers: list[FlightOffer] = []
        diagnostics: dict[str, object] = {}
        partial = False
        for source, got, err in results:
            diagnostics[source.value] = {"count": len(got), "error": err}
            partial = partial or bool(err)
            offers.extend(got)

        offers.sort(key=lambda o: (o.total_price, _offer_duration(o)))
        return FlightSearchResult(offers=offers, partial=partial, diagnostics=diagnostics)

    # ------------------------------------------------------------------ #
    def is_stale(self, offer: FlightOffer, *, now: datetime | None = None) -> bool:
        now = now or datetime.now(UTC)
        age = (now - offer.fare_timestamp).total_seconds()
        if age > FARE_MAX_AGE_SECONDS:
            return True
        return bool(offer.ticketing_deadline and now >= offer.ticketing_deadline)

    async def revalidate(self, offer: FlightOffer) -> FlightOffer:
        """Re-price the exact offer with the supplier. Raise if it moved."""
        adapter = cast(AirSupplierAdapter, self._registry.require(offer.source))
        fresh: FlightOffer = await adapter.reprice_flight(offer)
        if Decimal(fresh.total_price) != Decimal(offer.total_price):
            raise SupplierPriceChangedError(
                "flight fare changed on revalidation",
                supplier=offer.source.value,
                old_amount=float(offer.total_price),
                new_amount=float(fresh.total_price),
                currency=offer.currency,
            )
        return fresh


def _offer_duration(offer: FlightOffer) -> int:
    return sum(s.duration_minutes or 0 for s in offer.segments)
