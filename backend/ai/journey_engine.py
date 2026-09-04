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

from backend.content.service import ContentService
from backend.search.service import SearchService
from backend.travellers.dna import TravellerProfile
from integrations.base.models import Product, ProductType, SearchRequest


@dataclass
class JourneyItem:
    day: int
    date: date | None
    product: Product
    rationale: str
    #: C-Cube PointOfInterest ref for the docent layer, if this stop has one
    docent_poi_ref: str | None = None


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

    def as_dict(self) -> dict:
        return {
            "destination": self.destination,
            "start_date": self.start_date.isoformat() if self.start_date else None,
            "duration_days": self.duration_days,
            "currency": self.currency,
            "estimated_total": str(self.estimated_total),
            "partial_supply": self.partial_supply,
            "notes": self.notes,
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
