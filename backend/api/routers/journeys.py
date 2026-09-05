from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from backend.ai.journey_engine import JourneyEngine
from backend.api.deps import journey_engine
from backend.travellers.dna import (
    TravellerProfile,
    axes_from_dream_types,
    derive_traits,
    dna_from_interview,
)

router = APIRouter(prefix="/journeys", tags=["journeys", "companion"])


class TripInterview(BaseModel):
    destination: str = "Istanbul"
    country: str | None = None
    start_date: date | None = None
    duration_days: int = Field(default=5, ge=1, le=30)
    interests: list[str] = Field(default_factory=list)
    budget_total: float | None = None
    budget_currency: str = "USD"

    # ---- richer Traveller DNA interview (spec §11) — every field optional,
    # every answer a short pick or a number so the interview stays quick.
    dream_types: list[str] = Field(default_factory=list, description="어떤 여행을 꿈꾸시나요?")
    dream_other: str | None = None
    party_size: int = Field(default=1, ge=1, le=50, description="몇 명이 함께 하나요?")
    party_relation: str | None = Field(default=None, description="누구랑 함께 가세요?")
    party_relation_other: str | None = None
    rooms: dict[str, int] = Field(default_factory=dict, description="필요한 호텔 객실")
    rooms_other: str | None = None
    accessibility_needed: bool = False
    accessibility_notes: list[str] = Field(default_factory=list)
    accessibility_other: str | None = None
    special_occasion: str | None = None
    dietary: str | None = None
    dietary_other: str | None = None
    avoid: list[str] = Field(default_factory=list, description="피하고 싶은 것")
    avoid_other: str | None = None


def _profile_from_interview(interview: TripInterview) -> TravellerProfile:
    axes = axes_from_dream_types(interview.dream_types)
    interests = list(dict.fromkeys([*interview.interests, *axes]))  # dedup, order-preserving
    pace, walking, comfort = derive_traits(
        dream_types=interview.dream_types,
        party_relation=interview.party_relation,
        avoid=interview.avoid,
        accessibility_needed=interview.accessibility_needed,
    )
    return TravellerProfile(
        dna=dna_from_interview(interests),
        interests=interests,
        travel_pace=pace,
        walking_level=walking,
        comfort_level=comfort,
        budget_total=interview.budget_total,
        budget_currency=interview.budget_currency,
        dream_types=interview.dream_types,
        dream_other=interview.dream_other,
        party_relation=interview.party_relation,
        party_relation_other=interview.party_relation_other,
        party_size=interview.party_size,
        rooms=interview.rooms,
        rooms_other=interview.rooms_other,
        accessibility_needed=interview.accessibility_needed,
        accessibility_notes=interview.accessibility_notes,
        accessibility_other=interview.accessibility_other,
        special_occasion=interview.special_occasion,
        dietary=interview.dietary,
        dietary_other=interview.dietary_other,
        avoid=interview.avoid,
        avoid_other=interview.avoid_other,
    )


def _profile_dict(profile: TravellerProfile) -> dict:
    return {
        "budget_total": profile.budget_total,
        "budget_currency": profile.budget_currency,
        "travel_pace": profile.travel_pace.value,
        "walking_level": profile.walking_level,
        "comfort_level": profile.comfort_level.value,
        "party_size": profile.party_size,
        "party_relation": profile.party_relation,
        "party_relation_other": profile.party_relation_other,
        "rooms": profile.rooms,
        "rooms_other": profile.rooms_other,
        "accessibility_needed": profile.accessibility_needed,
        "accessibility_notes": profile.accessibility_notes,
        "accessibility_other": profile.accessibility_other,
        "special_occasion": profile.special_occasion,
        "dietary": profile.dietary,
        "dietary_other": profile.dietary_other,
        "avoid": profile.avoid,
        "avoid_other": profile.avoid_other,
    }


@router.post("/propose")
async def propose_journey(
    interview: TripInterview, engine: JourneyEngine = Depends(journey_engine)
) -> dict:
    """Companion V1 flow: Trip Interview -> Traveller DNA -> AI Journey Proposal.

    Prices/availability in the proposal come from supplier data via SearchService
    — the engine never invents them (Section 12). Dietary / accessibility / room
    signals are captured and returned for display (and SITE/Business hand-off)
    but do not filter supplier products yet — see `TravellerProfile` docstring.
    """
    profile = _profile_from_interview(interview)
    proposal = await engine.propose(
        profile,
        destination=interview.destination,
        start_date=interview.start_date,
        duration_days=interview.duration_days,
        country=interview.country,
    )
    return {
        "traveller_dna": profile.dna.scores,
        "traveller_profile": _profile_dict(profile),
        "proposal": proposal.as_dict(),
    }


@router.post("/propose-variants")
async def propose_journey_variants(
    interview: TripInterview, engine: JourneyEngine = Depends(journey_engine)
) -> dict:
    """4 differently-themed schedules ("여행 추천하기") from one search call —
    see `JourneyEngine.propose_variants`. Same grounding rules as /propose.
    """
    profile = _profile_from_interview(interview)
    variants = await engine.propose_variants(
        profile,
        destination=interview.destination,
        start_date=interview.start_date,
        duration_days=interview.duration_days,
        country=interview.country,
    )
    return {
        "traveller_dna": profile.dna.scores,
        "traveller_profile": _profile_dict(profile),
        "variants": [v.as_dict() for v in variants],
    }
