from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from backend.ai.journey_engine import JourneyEngine
from backend.api.deps import journey_engine
from backend.travellers.dna import TravellerProfile, dna_from_interview

router = APIRouter(prefix="/journeys", tags=["journeys", "companion"])


class TripInterview(BaseModel):
    destination: str
    country: str | None = None
    start_date: date | None = None
    duration_days: int = Field(default=5, ge=1, le=30)
    interests: list[str] = Field(default_factory=list)
    budget_total: float | None = None
    budget_currency: str = "USD"


@router.post("/propose")
async def propose_journey(
    interview: TripInterview, engine: JourneyEngine = Depends(journey_engine)
) -> dict:
    """Companion V1 flow: Trip Interview -> Traveller DNA -> AI Journey Proposal.

    Prices/availability in the proposal come from supplier data via SearchService
    — the engine never invents them (Section 12).
    """
    profile = TravellerProfile(
        dna=dna_from_interview(interview.interests),
        interests=interview.interests,
        budget_total=interview.budget_total,
        budget_currency=interview.budget_currency,
    )
    proposal = await engine.propose(
        profile,
        destination=interview.destination,
        start_date=interview.start_date,
        duration_days=interview.duration_days,
        country=interview.country,
    )
    return {"traveller_dna": profile.dna.scores, "proposal": proposal.as_dict()}
