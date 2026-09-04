"""BusinessService — the B2B workflow, reusing the shared orchestration layer.

    create_request → analyse → build_quote (Search + Pricing) → create_proposal
                   → approve_and_book (Booking) → settlement_summary

Reuses `SearchService`, `PricingService`, `BookingService`, `JourneyEngine`.
Per-account fare overrides (`Company.fare_overrides`) feed the commercial layer
(ShareValue 거래처별 운임 — docs/supplier-analysis/synthesis.md §C2).
"""

from __future__ import annotations

import secrets
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.ai.journey_engine import JourneyEngine
from backend.booking.service import BookingService, CreateBookingCommand
from backend.core.logging import get_logger
from backend.pricing.commercial import CommercialRule, CommercialRuleEngine
from backend.pricing.service import PricingService
from backend.search.service import SearchService
from backend.suppliers.registry import SupplierRegistry
from backend.travellers.dna import TravellerProfile, dna_from_interview
from database.models import Booking, Company, Proposal, Quote, QuoteItem, TravelRequest
from integrations.base.models import ProductType, SupplierSource

log = get_logger("business")

_INTEREST_WORDS = {
    "culture": ["culture", "museum", "역사", "문화", "heritage", "art"],
    "history": ["history", "ancient", "역사", "ruins"],
    "food": ["food", "dining", "culinary", "미식", "음식", "restaurant"],
    "relaxation": ["relax", "spa", "wellness", "휴식", "resort"],
    "adventure": ["adventure", "hike", "trek", "모험", "outdoor"],
    "nightlife": ["nightlife", "bar", "club"],
}


@dataclass
class BusinessService:
    session: AsyncSession
    registry: SupplierRegistry
    pricing: PricingService

    # ---- companies --------------------------------------------------- #
    async def list_companies(self) -> list[Company]:
        return list((await self.session.scalars(select(Company).order_by(Company.name))).all())

    async def create_company(
        self, *, name: str, account_code: str | None = None, contact_email: str | None = None,
        markup_pct: float | None = None,
    ) -> Company:
        overrides: dict = {}
        if markup_pct is not None:
            overrides = {"*": {"*": markup_pct}}
        company = Company(
            name=name, account_code=account_code, contact_email=contact_email,
            fare_overrides=overrides,
        )
        self.session.add(company)
        await self.session.flush()
        await self.session.refresh(company, ["requests"])
        return company

    # ---- request + analysis --------------------------------------- #
    async def create_request(
        self, *, company_id: str, title: str, destination: str | None, country: str | None,
        start_date: date | None, pax: int, brief: str | None,
    ) -> TravelRequest:
        req = TravelRequest(
            company_id=company_id,
            reference="REQ-" + secrets.token_hex(4).upper(),
            title=title, destination=destination, country=country,
            start_date=start_date, pax=pax, brief=brief,
            status="NEW",
        )
        req.analysis = self._analyse(brief or title)
        req.status = "ANALYSED"
        self.session.add(req)
        await self.session.flush()
        return req

    @staticmethod
    def _analyse(text: str) -> dict:
        low = text.lower()
        interests = [k for k, words in _INTEREST_WORDS.items() if any(w in low for w in words)]
        return {
            "interests": interests or ["culture", "food"],
            "notes": "keyword analysis — replace with the AI engine in a later phase",
        }

    # ---- quote ---------------------------------------------------- #
    async def build_quote(self, *, request_id: str, duration_days: int = 3) -> Quote:
        req = await self.session.get(TravelRequest, request_id) or await self.session.scalar(
            select(TravelRequest).where(TravelRequest.reference == request_id)
        )
        if req is None:
            raise KeyError(request_id)
        company = await self.session.get(Company, req.company_id)

        interests = list(req.analysis.get("interests", ["culture", "food"]))
        profile = TravellerProfile(dna=dna_from_interview(interests), interests=interests)
        engine = JourneyEngine(SearchService(self.registry))
        proposal = await engine.propose(
            profile,
            destination=req.destination or "Istanbul",
            start_date=req.start_date,
            duration_days=duration_days,
            country=req.country,
        )

        pricing = self._pricing_for(company)
        quote = Quote(
            request_id=req.id,
            reference="QUO-" + secrets.token_hex(4).upper(),
            currency="USD",
            valid_until=datetime.now(UTC) + timedelta(days=14),
        )
        supplier_t = customer_t = margin_t = Decimal("0")
        for it in proposal.items:
            try:
                q = await pricing.quote(
                    source=it.product.source,
                    product_id=it.product.id,
                    product_type=it.product.product_type,
                    travellers=req.pax,
                    travel_date=req.start_date,
                    channel="business",
                    customer_type="corporate",
                    corporate_client_id=company.id if company else None,
                )
            except Exception as exc:  # pragma: no cover - probe guard
                log.warning("quote_item_price_failed", product=it.product.id, error=str(exc))
                continue
            b = q.breakdown
            line_supplier = Decimal(b.supplier_price) * req.pax
            line_customer = Decimal(b.customer_price) * req.pax
            line_margin = line_customer - line_supplier
            quote.items.append(
                QuoteItem(
                    day=it.day,
                    product_id=it.product.id,
                    source=it.product.source.value,
                    product_type=it.product.product_type.value,
                    title=it.product.title,
                    quantity=req.pax,
                    supplier_price=line_supplier,
                    customer_price=line_customer,
                    margin=line_margin,
                    commercial=b.as_dict(),
                )
            )
            supplier_t += line_supplier
            customer_t += line_customer
            margin_t += line_margin

        quote.supplier_total = supplier_t
        quote.customer_total = customer_t
        quote.margin_total = margin_t
        self.session.add(quote)
        req.status = "QUOTED"
        await self.session.flush()
        await self.session.refresh(quote, ["items", "proposal"])
        return quote

    def _pricing_for(self, company: Company | None) -> PricingService:
        """A PricingService whose commercial engine honours this account's overrides."""
        if not company or not company.fare_overrides:
            return self.pricing
        rules: list[CommercialRule] = []
        for src, by_type in company.fare_overrides.items():
            for _ptype, pct in by_type.items():
                rules.append(
                    CommercialRule(
                        name=f"{company.name} negotiated",
                        source=None if src == "*" else SupplierSource(src),
                        corporate_client_id=company.id,
                        markup_pct=Decimal(str(pct)),
                        priority=10,
                    )
                )
        rules.append(CommercialRule())  # fallback
        return PricingService(self.registry, CommercialRuleEngine(rules))

    # ---- proposal ----------------------------------------------- #
    async def create_proposal(self, *, quote_id: str, narrative: str | None = None) -> Proposal:
        quote = await self.session.get(Quote, quote_id)
        if quote is None:
            raise KeyError(quote_id)
        proposal = Proposal(
            quote_id=quote.id,
            reference="PRP-" + secrets.token_hex(4).upper(),
            narrative=narrative or _default_narrative(quote),
            status="DRAFT",
        )
        self.session.add(proposal)
        quote.status = "SENT"
        req = await self.session.get(TravelRequest, quote.request_id)
        if req:
            req.status = "PROPOSED"
        await self.session.flush()
        return proposal

    # ---- approval + booking ----------------------------------- #
    async def approve_and_book(self, *, proposal_id: str) -> dict:
        proposal = await self.session.get(Proposal, proposal_id)
        if proposal is None:
            raise KeyError(proposal_id)
        quote = await self.session.get(Quote, proposal.quote_id)
        req = await self.session.get(TravelRequest, quote.request_id) if quote else None
        proposal.status = "APPROVED"
        proposal.approved_at = datetime.now(UTC)
        if quote:
            quote.status = "APPROVED"
        if req:
            req.status = "APPROVED"

        booking_svc = BookingService(self.session, self.registry, self.pricing)
        results = []
        for item in quote.items if quote else []:
            if item.source != SupplierSource.TRAVELSHOP.value:
                results.append({"item": item.title, "status": "SKIPPED_NO_BOOKING_CAPABILITY"})
                continue
            cmd = CreateBookingCommand(
                source=SupplierSource(item.source),
                product_id=item.product_id,
                product_type=ProductType(item.product_type),
                title=item.title,
                idempotency_key=f"biz-{proposal.reference}-{item.id}",
                travellers=item.quantity,
                travel_date=req.start_date if req else None,
                channel="business",
            )
            booking = await booking_svc.create(cmd)
            item.booking_reference = booking.reference
            results.append(
                {"item": item.title, "reference": booking.reference, "status": booking.status}
            )
        if req:
            req.status = "BOOKED"
        await self.session.flush()
        return {"proposal": proposal.reference, "bookings": results}

    # ---- operation / settlement ------------------------------- #
    async def company_bookings(self, company_id: str) -> list[dict]:
        refs = (
            await self.session.scalars(
                select(QuoteItem.booking_reference)
                .join(Quote, Quote.id == QuoteItem.quote_id)
                .join(TravelRequest, TravelRequest.id == Quote.request_id)
                .where(TravelRequest.company_id == company_id, QuoteItem.booking_reference.isnot(None))
            )
        ).all()
        if not refs:
            return []
        rows = (
            await self.session.scalars(select(Booking).where(Booking.reference.in_(refs)))
        ).all()
        return [
            {
                "reference": b.reference,
                "status": b.status,
                "source": b.source,
                "supplier_booking_id": b.supplier_booking_id,
                "customer_price": _s(b.customer_price),
                "gross_margin": _s(b.gross_margin),
            }
            for b in rows
        ]

    async def settlement_summary(self, company_id: str | None = None) -> dict:
        q = select(
            func.count(Quote.id),
            func.coalesce(func.sum(Quote.supplier_total), 0),
            func.coalesce(func.sum(Quote.customer_total), 0),
            func.coalesce(func.sum(Quote.margin_total), 0),
        ).join(TravelRequest, TravelRequest.id == Quote.request_id)
        if company_id:
            q = q.where(TravelRequest.company_id == company_id)
        n, supp, cust, margin = (await self.session.execute(q)).one()
        return {
            "quotes": int(n),
            "supplier_total": str(supp),
            "customer_total": str(cust),
            "margin_total": str(margin),
            "margin_pct": (
                round(float(margin) / float(cust) * 100, 1) if float(cust) else 0.0
            ),
        }

    # ---- module map (ShareValue Smart BM ↔ spec §14) ----------- #
    @staticmethod
    def module_map() -> list[dict]:
        # (group, module, implemented?, note)
        rows: list[tuple[str, str, bool, str]] = [
            ("고객 관리", "Companies / 거래처", True, "companies table + per-account fare overrides"),
            ("고객 관리", "Bulk customer import", False, ""),
            ("예약·판매관리", "Requests", True, "travel_requests + keyword analysis"),
            ("예약·판매관리", "Quotes / 견적", True, "quotes + quote_items with commercial breakdown"),
            ("예약·판매관리", "Proposals / 제안서", True, "proposals + approve -> booking"),
            ("예약·판매관리", "변경요청 관리 (change requests)", False,
             "state-machine CHANGE_REQUESTED lane (synthesis A5)"),
            ("예약·판매관리", "고객문의 및 답변", False, ""),
            ("전세기·단체", "Charter / group block", False,
             "reuse ShareValue air group path (synthesis C3)"),
            ("항공 BSP 관리", "발권/환불 DSR, BSP 빌링, ADM/ACM", False, "ShareValue Phase 4 + settlement"),
            ("여행상품 판매관리", "Invoice + itinerary send", False, ""),
            ("여행상품 판매관리", "Traveller insurance enrolment", False, ""),
            ("정산 / 마감", "Settlement summary", True, "supplier / customer / margin totals per account"),
            ("정산 / 마감", "PG 결제 및 입출금", False, ""),
            ("미수 / 미지급", "Receivables, commission payable", False, ""),
            ("기업고객 BTMS", "Corporate portal + expense approval", False, "ShareValue BTMS (synthesis C2)"),
            ("홈페이지 관리", "White-label config per client", False, ""),
            ("운임·메시지", "Kakao 알림톡 / email templates", False, ""),
        ]
        return [
            {
                "group": g,
                "module": m,
                "status": "implemented" if ok else "planned",
                "note": note,
            }
            for g, m, ok, note in rows
        ]


def _default_narrative(quote: Quote) -> str:
    return (
        f"제안서 {quote.reference} — 총 {len(quote.items)}개 구성 요소, "
        f"고객가 {quote.currency} {quote.customer_total} (마진 {quote.margin_total}). "
        "일정·포함사항·취소정책은 각 상품 상세를 따릅니다."
    )


def _s(v: object) -> str | None:
    return None if v is None else str(v)
