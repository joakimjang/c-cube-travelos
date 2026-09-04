"""AdminService — the operational read model behind `/admin`.

This is how you check the orchestration layer is actually wired: which suppliers
and capabilities are live, how routing resolves, what the commercial layer does
to a price, which bookings exist and what state they're in, and whether the
foundation's Definition-of-Done items still pass a live probe.

Read-only. No secrets. Never mutates supplier or booking state.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.config import settings
from backend.core.telemetry import call_stats, recent_calls
from backend.flights.service import FlightSearchService
from backend.pricing.commercial import CommercialRuleEngine, PricingContext, default_commercial_engine
from backend.pricing.service import PricingService
from backend.search.service import SearchService
from backend.suppliers.registry import SupplierRegistry
from backend.suppliers.routing import SourceRoutingEngine, default_routing_engine
from database.models import ApiLog, Booking, IdempotencyKey
from integrations.base.models import (
    FlightSearchRequest,
    ProductType,
    SearchRequest,
    SupplierSource,
)

_CAPABILITY_ORDER = (
    "search",
    "content",
    "availability",
    "pricing",
    "booking",
    "cancellation",
    "modification",
    "refund",
    "webhook",
)

#: a live probe slower than this is reported as "지연 / degraded"
_SLOW_MS = 800.0

# machine status values -> the dashboard maps these to 정상 / 지연 / 에러, 조치 필요 / 확인
STATUS_OK = "ok"
STATUS_DEGRADED = "degraded"
STATUS_ERROR = "error"
STATUS_INFO = "info"


@dataclass
class Probe:
    """One health line on the Coverage tab.

    `error` + `checklist` are only shown when the row is expanded — `checklist`
    is the "점검 항목" (what to inspect / how to fix).
    """

    item: str
    status: str
    detail: str
    latency_ms: float | None = None
    error: str | None = None
    checklist: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "item": self.item,
            "status": self.status,
            "detail": self.detail,
            "latency_ms": None if self.latency_ms is None else round(self.latency_ms, 1),
            "error": self.error,
            "checklist": self.checklist,
        }


@dataclass
class AdminService:
    registry: SupplierRegistry
    routing: SourceRoutingEngine = default_routing_engine
    commercial: CommercialRuleEngine = default_commercial_engine

    # ------------------------------------------------------------------ #
    def system(self) -> dict[str, Any]:
        return {
            "env": settings.env,
            "debug": settings.debug,
            "supplier_mode": settings.supplier_mode.value,
            "database": _redact_dsn(settings.database_url),
            "redis": "configured" if settings.redis_url else "in-process fallback",
            "feature_flags": {
                "travelshop": settings.enable_travelshop,
                "myrealtrip": settings.enable_myrealtrip,
                "sharevalue": settings.enable_sharevalue,
            },
            "enabled_sources": [s.value for s in settings.enabled_sources],
            "registered_adapters": [s.value for s in self.registry.sources()],
            "commercial_default": {
                "markup_pct": settings.default_markup_pct,
                "service_fee": settings.default_service_fee,
            },
        }

    def suppliers(self) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for source in self.registry.sources():
            adapter = self.registry.require(source)
            caps = adapter.capabilities
            out.append(
                {
                    "source": source.value,
                    "adapter": type(adapter).__name__,
                    "mode": "mock" if "Mock" in type(adapter).__name__ else "live",
                    "capabilities": {c: caps.supports(c) for c in _CAPABILITY_ORDER},
                }
            )
        return out

    def routing_view(self) -> dict[str, Any]:
        rules = [
            {
                "category": rule.category,
                "primary": rule.primary.value,
                "secondary": [s.value for s in rule.secondary],
            }
            for rule in self.routing.all_rules()
        ]
        enabled = settings.enabled_sources
        samples = []
        for pt in ProductType:
            for country in (None, "KR"):
                resolved = self.routing.resolve(pt, country=country, enabled=enabled)
                samples.append(
                    {
                        "product_type": pt.value,
                        "country": country or "*",
                        "category": self.routing.category_for(pt, country),
                        "resolves_to": [s.value for s in resolved],
                    }
                )
        return {"rules": rules, "resolution_samples": samples}

    def commercial_view(self) -> dict[str, Any]:
        rules = [
            {
                "name": r.name,
                "priority": r.priority,
                "matcher": {
                    k: (v.value if hasattr(v, "value") else str(v))
                    for k, v in {
                        "source": r.source,
                        "product_type": r.product_type,
                        "customer_type": r.customer_type,
                        "channel": r.channel,
                        "corporate_client_id": r.corporate_client_id,
                        "promotion_code": r.promotion_code,
                    }.items()
                    if v is not None
                },
                "effect": {
                    "markup_pct": str(r.markup_pct),
                    "markup_flat": str(r.markup_flat),
                    "service_fee": str(r.service_fee),
                    "discount_pct": str(r.discount_pct),
                    "discount_flat": str(r.discount_flat),
                    "payment_fee_pct": str(r.payment_fee_pct),
                },
            }
            for r in self.commercial.all_rules()
        ]
        example = self.commercial.compute(
            supplier_price=Decimal("100"),
            currency="USD",
            ctx=PricingContext(
                source=SupplierSource.TRAVELSHOP, product_type=ProductType.ACTIVITY
            ),
            tax=Decimal("8"),
        )
        return {"rules": rules, "worked_example_supplier_100_usd": example.as_dict()}

    def telemetry(self) -> dict[str, Any]:
        return {"stats": call_stats(), "recent": recent_calls(limit=80)}

    # ------------------------------------------------------------------ #
    async def bookings(self, session: AsyncSession, limit: int = 50) -> dict[str, Any]:
        rows = (
            await session.scalars(
                select(Booking).order_by(Booking.created_at.desc()).limit(limit)
            )
        ).all()
        by_status: dict[str, int] = {}
        gross = Decimal("0")
        items = []
        for b in rows:
            by_status[b.status] = by_status.get(b.status, 0) + 1
            if b.gross_margin is not None:
                gross += Decimal(b.gross_margin)
            items.append(
                {
                    "reference": b.reference,
                    "status": b.status,
                    "channel": b.channel,
                    "source": b.source,
                    "supplier_booking_id": b.supplier_booking_id,
                    "confirmed": bool(b.supplier_booking_id)
                    and b.status in ("CONFIRMED", "TICKETED", "VOUCHER_ISSUED", "COMPLETED"),
                    "currency": b.currency,
                    "customer_price": _s(b.customer_price),
                    "supplier_price": _s(b.supplier_price),
                    "gross_margin": _s(b.gross_margin),
                    "created_at": b.created_at.isoformat(),
                    "events": [
                        {"from": e.from_state, "to": e.to_state, "at": e.created_at.isoformat(),
                         "detail": e.detail}
                        for e in b.events
                    ],
                }
            )
        idem_count = await session.scalar(select(func.count()).select_from(IdempotencyKey)) or 0
        api_log_count = await session.scalar(select(func.count()).select_from(ApiLog)) or 0
        return {
            "count": len(items),
            "by_status": by_status,
            "gross_margin_total": str(gross),
            "idempotency_keys": int(idem_count),
            "api_log_rows": int(api_log_count),
            "bookings": items,
        }

    # ------------------------------------------------------------------ #
    async def coverage(self) -> dict[str, Any]:
        """Definition-of-Done (spec §35), each item probed live.

        Every probe returns one of: `ok` (정상), `degraded` (지연 — worked but
        slow / partial), `error` (에러, 조치 필요) or `info` (확인 — a static
        fact). `error` / `degraded` rows carry an `error` message and a
        `checklist` of what to inspect.
        """
        probes: list[Probe] = []

        # --- adapters registered -------------------------------------- #
        n = len(self.registry.sources())
        probes.append(
            Probe(
                "Supplier adapters registered",
                STATUS_OK if n else STATUS_ERROR,
                f"{n} adapter(s): {', '.join(s.value for s in self.registry.sources()) or '—'}",
                error=None if n else "the registry built zero adapters",
                checklist=[]
                if n
                else [
                    "CCUBE_ENABLE_TRAVELSHOP / MYREALTRIP / SHAREVALUE 중 최소 하나 true 인지 확인",
                    "서버 시작 로그의 `supplier_enabled` / `supplier_disabled` 라인 확인",
                    "backend/suppliers/registry.py 의 _build_adapters 예외 여부 확인",
                ],
            )
        )
        for src in (SupplierSource.TRAVELSHOP, SupplierSource.MYREALTRIP, SupplierSource.SHAREVALUE):
            present = src in self.registry
            flag = f"CCUBE_ENABLE_{src.value.upper()}"
            probes.append(
                Probe(
                    f"{src.value} adapter",
                    STATUS_OK if present else STATUS_DEGRADED,
                    "registered" if present else "disabled by feature flag",
                    error=None if present else f"{flag}=false — this source is not routable",
                    checklist=[]
                    if present
                    else [
                        f"운영에 필요하면 {flag}=true 로 설정 후 서버 재시작",
                        "라이브로 붙이려면 integrations/"
                        f"{src.value}/README.md 의 §34 체크리스트 완료",
                    ],
                )
            )

        # --- unified search probe (timed) --------------------------- #
        search = SearchService(self.registry, enabled_sources=settings.enabled_sources)
        probes.append(await self._probe_search(search))

        # --- flight search probe ----------------------------------- #
        probes.extend(await self._probe_flights())

        # --- pricing / commercial probe ---------------------------- #
        probes.append(await self._probe_pricing(search))

        # --- infra / environment ----------------------------------- #
        redis_ok = bool(settings.redis_url)
        probes.append(
            Probe(
                "Cache backend",
                STATUS_OK if redis_ok else STATUS_DEGRADED,
                "redis" if redis_ok else "in-process fallback",
                error=None if redis_ok else "CCUBE_REDIS_URL not set — using an in-memory dict",
                checklist=[]
                if redis_ok
                else [
                    "단일 로컬 프로세스면 무방 — 재시작/다중 인스턴스 간 캐시는 공유되지 않음",
                    "`docker compose up -d redis` 후 CCUBE_REDIS_URL=redis://localhost:6379/0 설정",
                ],
            )
        )

        # --- live-integration readiness (intentionally not done) ---- #
        probes.append(
            Probe(
                "Live supplier integrations",
                STATUS_DEGRADED,
                f"supplier_mode={settings.supplier_mode.value} — all suppliers are mocks",
                error="live adapters are TODO:VERIFY_EXTERNAL_API skeletons (foundation phase)",
                checklist=[
                    "공급사별 §33 상용 + §34 기술/법무 질문 답변 기록",
                    "integrations/<vendor>/{client,models,mapper}.py 의 실제 스키마 반영",
                    "SupplierIntegration 행에 base_url + credential_reference(시크릿 매니저) 설정",
                    "contract 테스트 통과 후 CCUBE_SUPPLIER_MODE=live + 해당 ENABLE_* 플래그",
                ],
            )
        )

        # --- static facts (verified true) -------------------------- #
        for item, detail in (
            ("Booking state machine", "DRAFT→PRICE_CHECK→AVAILABLE→BOOKING_PENDING→CONFIRMED"),
            ("Idempotency implemented", "idempotency_keys table + mandatory Idempotency-Key header"),
            (
                "Supplier failures isolated",
                "SearchService / FlightSearchService catch SupplierError, mark partial",
            ),
            (
                "External API assumptions marked",
                "TODO: VERIFY_EXTERNAL_API in every integrations/*/{config,models,client,adapter}.py",
            ),
        ):
            probes.append(Probe(item, STATUS_INFO, detail))

        probes.append(
            Probe(
                "No production credentials committed",
                STATUS_OK if settings.supplier_mode.value == "mock" else STATUS_DEGRADED,
                f"supplier_mode={settings.supplier_mode.value}",
                error=None
                if settings.supplier_mode.value == "mock"
                else "live mode active — confirm every credential is resolved from a secret manager",
                checklist=[]
                if settings.supplier_mode.value == "mock"
                else ["`.env` / repo에 실제 키가 없는지 확인", "credential_reference 만 커밋되는지 확인"],
            )
        )

        summary = dict.fromkeys((STATUS_OK, STATUS_DEGRADED, STATUS_ERROR, STATUS_INFO), 0)
        for p in probes:
            summary[p.status] = summary.get(p.status, 0) + 1
        return {
            "summary": summary,
            "action_required": summary[STATUS_ERROR],
            "degraded": summary[STATUS_DEGRADED],
            "probes": [p.as_dict() for p in probes],
        }

    # ------------------------------------------------------------------ #
    async def _probe_search(self, search: SearchService) -> Probe:
        t0 = time.perf_counter()
        try:
            res = await search.search(
                SearchRequest(
                    destination="Istanbul",
                    country="TR",
                    product_types=[ProductType.TOUR, ProductType.ACTIVITY],
                    interests=["culture"],
                )
            )
        except Exception as exc:  # pragma: no cover - probe guard
            return Probe(
                "Unified search returns normalized products",
                STATUS_ERROR,
                "probe raised an exception",
                error=f"{type(exc).__name__}: {exc}",
                checklist=[
                    "서버 로그의 traceback 확인",
                    "SearchService.search 가 SupplierError 외 예외를 상위로 던지는지 확인",
                    "Source Routing 탭에서 대상 카테고리가 활성 공급사로 해석되는지 확인",
                ],
            )
        ms = (time.perf_counter() - t0) * 1000
        if res.total == 0:
            return Probe(
                "Unified search returns normalized products",
                STATUS_ERROR,
                f"0 products (in {ms:.0f}ms)",
                latency_ms=ms,
                error=f"search returned nothing. diagnostics={json.dumps(res.diagnostics)}",
                checklist=[
                    "Suppliers 탭에서 대상 공급사의 `search` capability 확인",
                    "Source Routing 탭에서 GLOBAL_ACTIVITY 해석 결과 확인",
                    "mock 모드면 integrations/*/fixtures.py 에 시드 상품이 있는지 확인",
                    "live 모드면 Supplier Calls 탭에서 auth/timeout 에러 확인",
                ],
            )
        if res.partial or ms > _SLOW_MS:
            reason = (
                "한 개 이상 공급사가 응답하지 않아 partial 결과"
                if res.partial
                else f"응답 지연 {ms:.0f}ms (> {_SLOW_MS:.0f}ms)"
            )
            return Probe(
                "Unified search returns normalized products",
                STATUS_DEGRADED,
                f"{res.total} products, {ms:.0f}ms, partial={res.partial}",
                latency_ms=ms,
                error=f"{reason}. diagnostics={json.dumps(res.diagnostics)}",
                checklist=[
                    "Supplier Calls 탭에서 느리거나 실패한 공급사 식별",
                    "live 모드면 해당 공급사 네트워크 / rate-limit / timeout 점검",
                    "장애가 지속되면 Source Routing 우선순위 조정",
                ],
            )
        return Probe(
            "Unified search returns normalized products",
            STATUS_OK,
            f"{res.total} products in {ms:.0f}ms",
            latency_ms=ms,
        )

    async def _probe_flights(self) -> list[Probe]:
        flights = FlightSearchService(self.registry)
        t0 = time.perf_counter()
        try:
            dep = date.today() + timedelta(days=30)
            fr = await flights.search(
                FlightSearchRequest(origin="ICN", destination="IST", departure_date=dep)
            )
        except Exception as exc:  # pragma: no cover
            return [
                Probe(
                    "Flight model returns normalized offers",
                    STATUS_ERROR,
                    "probe raised an exception",
                    error=f"{type(exc).__name__}: {exc}",
                    checklist=[
                        "서버 로그 traceback 확인",
                        "ShareValue air 어댑터가 등록/활성인지 (Suppliers 탭)",
                        "FlightSearchService._sources 가 AirSupplierAdapter 를 찾는지 확인",
                    ],
                )
            ]
        ms = (time.perf_counter() - t0) * 1000
        if not fr.offers:
            return [
                Probe(
                    "Flight model returns normalized offers",
                    STATUS_ERROR,
                    f"0 offers ({ms:.0f}ms)",
                    latency_ms=ms,
                    error=f"no flight offers. diagnostics={json.dumps(fr.diagnostics)}",
                    checklist=[
                        "CCUBE_ENABLE_SHAREVALUE=true 인지 확인",
                        "Source Routing 탭 FLIGHT 규칙이 sharevalue 로 해석되는지 확인",
                        "live 모드면 GDS/PCC 자격증명 및 Smart Booking 연결 확인",
                    ],
                )
            ]
        out = [
            Probe(
                "Flight model returns normalized offers",
                STATUS_DEGRADED if ms > _SLOW_MS else STATUS_OK,
                f"{len(fr.offers)} offers, ranked by price ({ms:.0f}ms)",
                latency_ms=ms,
                error=None if ms <= _SLOW_MS else f"응답 지연 {ms:.0f}ms",
                checklist=[] if ms <= _SLOW_MS else ["Supplier Calls 탭에서 sharevalue latency 확인"],
            )
        ]
        ts_ok = all(o.fare_timestamp is not None for o in fr.offers)
        dl_ok = all(o.ticketing_deadline is not None for o in fr.offers)
        out.append(
            Probe(
                "Price validation represented (fare timestamp)",
                STATUS_OK if (ts_ok and dl_ok) else STATUS_DEGRADED,
                "every offer carries fare_timestamp"
                + ("" if dl_ok else " (일부 offer 에 ticketing_deadline 없음)"),
                error=None if (ts_ok and dl_ok) else "일부 offer 에 fare_timestamp/ticketing_deadline 누락",
                checklist=[]
                if (ts_ok and dl_ok)
                else [
                    "integrations/sharevalue/mapper.py 의 to_offer 가 lastTicketingDate 를 매핑하는지 확인",
                    "공급사 응답에 해당 필드가 실제로 오는지 (§34 기술 항목) 확인",
                ],
            )
        )
        return out

    async def _probe_pricing(self, search: SearchService) -> Probe:
        pricing = PricingService(self.registry)
        try:
            products = (
                await search.search(SearchRequest(destination="Istanbul", country="TR"))
            ).products
            if not products:
                return Probe(
                    "Commercial layer applied (markup/fees)",
                    STATUS_ERROR,
                    "no product to price",
                    error="upstream search returned nothing to quote",
                    checklist=["먼저 'Unified search' 프로브 항목을 해결"],
                )
            p = products[0]
            q = await pricing.quote(source=p.source, product_id=p.id, product_type=p.product_type)
        except Exception as exc:  # pragma: no cover
            return Probe(
                "Commercial layer applied (markup/fees)",
                STATUS_ERROR,
                "probe raised an exception",
                error=f"{type(exc).__name__}: {exc}",
                checklist=[
                    "PricingService.quote / CommercialRuleEngine.compute traceback 확인",
                    "Commercial 탭에서 활성 규칙이 최소 하나 있는지 확인",
                ],
            )
        ok = q.breakdown.customer_price > q.supplier_total
        return Probe(
            "Commercial layer applied (markup/fees)",
            STATUS_OK if ok else STATUS_DEGRADED,
            f"supplier {q.supplier_total} → customer {q.breakdown.customer_price} "
            f"(rule: {q.breakdown.rule_applied})",
            error=None if ok else "customer_price 가 supplier_price 보다 크지 않음 — markup 미적용",
            checklist=[]
            if ok
            else [
                "Commercial 탭의 worked example 확인",
                "매칭된 규칙의 markup_pct / markup_flat 이 0 이 아닌지 확인",
                "CCUBE_DEFAULT_MARKUP_PCT 값 확인",
            ],
        )

    def phase_map(self) -> list[dict[str, Any]]:
        """Where each spec phase stands (§26 / §31)."""
        done = "done"
        partial = "partial"
        todo = "todo"
        return [
            {"phase": "0 · Architecture", "status": done,
             "note": "monorepo, FastAPI, SQLAlchemy/Alembic, auth, logging, CI"},
            {"phase": "1 · Canonical Travel Core", "status": done,
             "note": "canonical Product/Supplier/Booking models + search/pricing/booking abstractions"},
            {"phase": "2 · TravelShop", "status": partial,
             "note": "mock adapter complete; live client is a TODO:VERIFY skeleton"},
            {"phase": "3 · MyRealTrip", "status": partial,
             "note": "mock adapter (no booking capability yet — deep-link only)"},
            {"phase": "4 · ShareValue Air", "status": partial,
             "note": "mock air adapter: search/reprice/PNR/ticket/cancel; live client TODO"},
            {"phase": "5 · Unified Search", "status": done, "note": "SearchService + FlightSearchService"},
            {"phase": "6 · Companion V1 backend", "status": done,
             "note": "journey engine + /journeys/propose; V1 UI scaffold at /companion"},
            {"phase": "7 · C-Cube Business", "status": partial,
             "note": "workflow skeleton at /business — request→quote→proposal→approve→settlement"},
            {"phase": "8 · C-Cube SITE/DMC", "status": todo, "note": "package stub only"},
        ]


def _s(v: object) -> str | None:
    return None if v is None else str(v)


def _redact_dsn(dsn: str) -> str:
    # postgresql+asyncpg://user:pass@host:port/db  ->  hide credentials
    if "://" not in dsn:
        return dsn
    scheme, rest = dsn.split("://", 1)
    if "@" in rest:
        rest = "***@" + rest.split("@", 1)[1]
    return f"{scheme}://{rest}"
