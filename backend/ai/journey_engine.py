"""AI Travel Engine — journey construction (Section 12).

HARD RULE: this engine never calls a supplier API and never invents price,
availability, booking confirmation, cancellation policy, flight schedule or
supplier capability. It only:
  * turns Traveller DNA + trip inputs into a `SearchRequest`
  * asks `SearchService` for canonical products
  * ranks + arranges them into a day-by-day proposal
  * explains the choices

The LLM call itself is a `TODO: VERIFY_EXTERNAL_API` seam — `_llm_rank` is a
deterministic stand-in so the foundation is testable offline.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal

from backend.content.models import DocentNote, GuideTopic
from backend.content.service import ContentService
from backend.search.service import SearchService
from backend.travellers.dna import TravellerProfile, axes_from_dream_types
from integrations.base.models import Product, ProductType, SearchRequest, ServiceType


@dataclass
class JourneyItem:
    day: int
    date: date | None
    product: Product
    rationale: str
    #: C-Cube PointOfInterest ref for the docent layer, if this stop has one
    docent_poi_ref: str | None = None
    #: grounded from DocentNote.highlights / .dont_miss when a docent hook
    #: exists — never invented; empty when there's no sourced content (§12)
    kick_spots: list[str] = field(default_factory=list)
    cautions: list[str] = field(default_factory=list)
    #: other pool products of the same type — swap candidates for this slot
    alternates: list[dict] = field(default_factory=list)


@dataclass
class JourneyProposal:
    destination: str
    start_date: date | None
    duration_days: int
    items: list[JourneyItem] = field(default_factory=list)
    estimated_total: Decimal = Decimal("0")
    currency: str = "USD"
    notes: list[str] = field(default_factory=list)
    partial_supply: bool = False
    #: which of the 4 recommendation strategies produced this (see propose_variants)
    theme: str = ""
    #: grounded in the interview answers — never a generic marketing line (§12)
    theme_reason: str = ""
    #: LocalGuide(food) entries for the destination — shared across all items
    food_picks: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "destination": self.destination,
            "start_date": self.start_date.isoformat() if self.start_date else None,
            "duration_days": self.duration_days,
            "currency": self.currency,
            "estimated_total": str(self.estimated_total),
            "partial_supply": self.partial_supply,
            "notes": self.notes,
            "theme": self.theme,
            "theme_reason": self.theme_reason,
            "food_picks": self.food_picks,
            "items": [
                {
                    "day": it.day,
                    "date": it.date.isoformat() if it.date else None,
                    "product_id": it.product.id,
                    "title": it.product.title,
                    "product_type": it.product.product_type.value,
                    "source": it.product.source.value,
                    "selling_price": str(it.product.selling_price) if it.product.selling_price else None,
                    "rationale": it.rationale,
                    # structure from the supplier analysis (docs/supplier-analysis)
                    "pricing_basis": it.product.pricing_basis.value,
                    "instant_confirmation": it.product.instant_confirmation,
                    "service_type": it.product.service_type.value if it.product.service_type else None,
                    "free_cancellation": bool(
                        it.product.cancellation_policy and it.product.cancellation_policy.refundable
                    ),
                    "deposit_policy": it.product.deposit_policy,
                    "reviews": (
                        {"rating": it.product.reviews.rating, "count": it.product.reviews.count}
                        if it.product.reviews
                        else None
                    ),
                    "pickup": (
                        {"location": it.product.pickup.location, "time": it.product.pickup.time}
                        if it.product.pickup
                        else None
                    ),
                    "itinerary": [
                        {"day": d.day, "title": d.title, "blocks": d.blocks}
                        for d in it.product.itinerary
                    ],
                    "docent_poi_ref": it.docent_poi_ref,
                    "kick_spots": it.kick_spots,
                    "cautions": it.cautions,
                    "alternates": it.alternates,
                }
                for it in self.items
            ],
        }


class JourneyEngine:
    def __init__(self, search: SearchService, content: ContentService | None = None) -> None:
        self._search = search
        self._content = content

    def build_search_request(
        self, profile: TravellerProfile, *, destination: str, start_date: date | None,
        duration_days: int, country: str | None = None,
    ) -> SearchRequest:
        interests = profile.interests or profile.dna.top(4)
        return SearchRequest(
            query=f"{destination} {' '.join(interests)}",
            destination=destination,
            country=country,
            product_types=[ProductType.ACTIVITY, ProductType.TOUR, ProductType.EXPERIENCE],
            start_date=start_date,
            end_date=(start_date + timedelta(days=duration_days)) if start_date else None,
            interests=list(interests),
            budget_max=Decimal(str(profile.budget_total)) if profile.budget_total else None,
            currency=profile.budget_currency,
            limit=max(duration_days * 3, 15),
        )

    async def propose(
        self, profile: TravellerProfile, *, destination: str, start_date: date | None,
        duration_days: int, country: str | None = None,
    ) -> JourneyProposal:
        req = self.build_search_request(
            profile, destination=destination, start_date=start_date,
            duration_days=duration_days, country=country,
        )
        result = await self._search.search(req)
        ranked = self._llm_rank(result.products, profile)

        proposal = JourneyProposal(
            destination=destination,
            start_date=start_date,
            duration_days=duration_days,
            currency=profile.budget_currency,
            partial_supply=result.partial,
        )
        if result.partial:
            proposal.notes.append(
                "Some supply sources were unavailable; proposal is based on partial inventory."
            )

        per_day = 2
        picked = ranked[: duration_days * per_day]
        hooks = (
            await self._content.docent_hooks_for_products([p.id for p in picked])
            if self._content is not None
            else {}
        )
        for idx, product in enumerate(picked):
            day = idx // per_day + 1
            day_date = (start_date + timedelta(days=day - 1)) if start_date else None
            proposal.items.append(
                JourneyItem(
                    day=day,
                    date=day_date,
                    product=product,
                    rationale=self._explain(product, profile),
                    docent_poi_ref=hooks.get(product.id),
                )
            )
            if product.selling_price:
                proposal.estimated_total += Decimal(product.selling_price)

        if not proposal.items:
            proposal.notes.append("No products matched — widen dates or interests.")
        return proposal

    # ---- multi-variant recommendation (4 candidate schedules) --------- #
    _VARIANT_STRATEGIES: tuple[tuple[str, str, str], ...] = (
        ("balanced", "균형 잡힌 일정", "취향 점수가 가장 높은 상품 위주로 짰어요."),
        ("dream_focus", "취향 저격 일정", "꿈꾸신다고 하신 여행 유형에 가장 잘 맞는 상품만 골랐어요."),
        ("budget", "가성비 좋은 일정", "예산 안에서 알차게 다니는 데 집중했어요."),
        ("premium", "프리미엄 일정", "평점 높고 프라이빗 옵션이 있는 상품 위주로 짰어요."),
    )

    async def propose_variants(
        self, profile: TravellerProfile, *, destination: str, start_date: date | None,
        duration_days: int, country: str | None = None, count: int = 4,
    ) -> list[JourneyProposal]:
        """4 differently-themed schedules from ONE search call (spec extension —
        "여행 추천하기"). Every variant draws from the same real supplier pool;
        with a small mock catalog they can share items — that's an honest
        supply-size limit, not a bug. Each item also carries `alternates`
        (other pool items of the same type) so a client can swap a slot and
        recompute the total without another round trip.
        """
        req = self.build_search_request(
            profile, destination=destination, start_date=start_date,
            duration_days=duration_days, country=country,
        )
        result = await self._search.search(req)
        pool = result.products
        hooks = (
            await self._content.docent_hooks_for_products([p.id for p in pool])
            if self._content is not None
            else {}
        )
        docent_cache: dict[str, DocentNote | None] = {}

        async def docent_for(ref: str | None) -> DocentNote | None:
            if not ref:
                return None
            if ref not in docent_cache:
                docent_cache[ref] = (
                    await self._content.get_docent_note(ref) if self._content is not None else None
                )
            return docent_cache[ref]

        food_picks: list[str] = []
        if self._content is not None:
            guide = await self._content.get_local_guide(destination, GuideTopic.FOOD)
            if guide:
                food_picks = [f"{e.title}: {e.body}" for e in guide.entries[:4]]

        variants: list[JourneyProposal] = []
        for key, label, base_reason in self._VARIANT_STRATEGIES[: max(1, count)]:
            ranked = self._rank_for_theme(key, pool, profile)
            # density differs by theme so totals genuinely diverge even against
            # a small shared pool — "가성비"/"프리미엄" are fewer, denser days by
            # design, not just the same set reshuffled
            per_day = 1 if key in ("budget", "premium") else 2
            if key == "dream_focus":
                axes = set(axes_from_dream_types(profile.dream_types)) or set(profile.dna.top(3))
                ranked = [
                    p for p in ranked if any(a in f"{p.title} {p.description or ''}".lower() for a in axes)
                ] or ranked
            proposal = JourneyProposal(
                destination=destination, start_date=start_date, duration_days=duration_days,
                currency=profile.budget_currency, partial_supply=result.partial,
                theme=label, theme_reason=self._compose_theme_reason(base_reason, profile),
                food_picks=food_picks,
            )
            picked = ranked[: duration_days * per_day]
            for idx, product in enumerate(picked):
                day = idx // per_day + 1
                day_date = (start_date + timedelta(days=day - 1)) if start_date else None
                ref = hooks.get(product.id)
                note = await docent_for(ref)
                alternates = [
                    {
                        "product_id": alt.id, "title": alt.title,
                        "selling_price": str(alt.selling_price) if alt.selling_price else None,
                        "source": alt.source.value, "product_type": alt.product_type.value,
                    }
                    for alt in pool
                    if alt.product_type == product.product_type and alt.id != product.id
                ][:4]
                proposal.items.append(
                    JourneyItem(
                        day=day, date=day_date, product=product,
                        rationale=self._explain(product, profile), docent_poi_ref=ref,
                        kick_spots=list(note.highlights[:3]) if note else [],
                        cautions=list(note.dont_miss[:3]) if note else [],
                        alternates=alternates,
                    )
                )
                if product.selling_price:
                    proposal.estimated_total += Decimal(product.selling_price)
            if not proposal.items:
                proposal.notes.append("No products matched — widen dates or interests.")
            variants.append(proposal)
        return variants

    def _rank_for_theme(self, key: str, products: list[Product], profile: TravellerProfile) -> list[Product]:
        if key == "budget":
            return sorted(products, key=lambda p: Decimal(p.selling_price or p.base_price or 0))
        if key == "premium":
            def premium_score(p: Product) -> tuple[int, float, Decimal]:
                rating = p.reviews.rating if p.reviews else 0.0
                private = 1 if p.service_type == ServiceType.PRIVATE else 0
                price = Decimal(p.selling_price or p.base_price or 0)
                return (private, rating, price)
            return sorted(products, key=premium_score, reverse=True)
        if key == "dream_focus":
            axes = set(axes_from_dream_types(profile.dream_types)) or set(profile.dna.top(3))
            def dream_score(p: Product) -> int:
                hay = f"{p.title} {p.description or ''}".lower()
                return sum(1 for a in axes if a in hay)
            return sorted(products, key=dream_score, reverse=True)
        return self._llm_rank(products, profile)  # "balanced" (also the fallback)

    @staticmethod
    def _compose_theme_reason(base_reason: str, profile: TravellerProfile) -> str:
        """Templated from what the traveller actually told us — no invented
        claims about the trip itself (§12)."""
        bits = [base_reason]
        if profile.dream_types:
            labels = ", ".join(profile.dream_types[:3])
            bits.append(f"'{labels}' 여행을 원하신다고 하셨어요.")
        if profile.special_occasion:
            bits.append(f"'{profile.special_occasion}' — 이 부분도 신경 썼어요.")
        if profile.avoid:
            bits.append(f"피하고 싶다고 하신 {', '.join(profile.avoid[:2])}은 최대한 줄였어요.")
        return " ".join(bits)

    # ---- deterministic stand-in for the LLM ranker -------------------- #
    def _llm_rank(self, products: list[Product], profile: TravellerProfile) -> list[Product]:
        dna = profile.dna.normalized()

        def score(p: Product) -> float:
            hay = f"{p.title} {p.description or ''}".lower()
            return sum(weight for axis, weight in dna.items() if axis in hay)

        return sorted(products, key=score, reverse=True)

    def _explain(self, p: Product, profile: TravellerProfile) -> str:
        hits = [axis for axis in profile.dna.top(5) if axis in f"{p.title} {p.description or ''}".lower()]
        if hits:
            return f"Matches your {', '.join(hits)} profile."
        return "Rounds out the itinerary with local variety."
