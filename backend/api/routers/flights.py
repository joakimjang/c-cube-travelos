from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from backend.api.deps import flight_service
from backend.flights.service import FlightSearchService
from integrations.base.models import FlightOffer, FlightSearchRequest

router = APIRouter(prefix="/flights", tags=["flights"])


class FlightSearchApiResponse(BaseModel):
    offers: list[FlightOffer]
    partial: bool
    diagnostics: dict


@router.post("/search", response_model=FlightSearchApiResponse)
async def search_flights(
    request: FlightSearchRequest, service: FlightSearchService = Depends(flight_service)
) -> FlightSearchApiResponse:
    """Air search (Section 7). ShareValue is the first-class backend.

    Every offer carries `fare_timestamp` + `ticketing_deadline`. Revalidate
    before payment — a stale fare is never a confirmed fare.
    """
    result = await service.search(request)
    return FlightSearchApiResponse(
        offers=result.offers, partial=result.partial, diagnostics=result.diagnostics
    )
