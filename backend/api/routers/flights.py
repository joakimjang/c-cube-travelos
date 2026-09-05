from __future__ import annotations

from fastapi import APIRouter, Depends, Header, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.deps import flight_service, registry_dep
from backend.flights.booking import BookFlightCommand, FlightBookingService, IdempotencyConflict
from backend.flights.service import FlightSearchService
from backend.suppliers.registry import SupplierRegistry
from database.session import get_session
from integrations.base.models import FlightOffer, FlightSearchRequest, Passenger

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


class BookFlightBody(BaseModel):
    offer: FlightOffer = Field(description="the exact offer returned by /flights/search")
    passengers: list[Passenger] = Field(min_length=1)
    contact_email: str | None = None


async def _flight_booking_service(
    session: AsyncSession = Depends(get_session),
    registry: SupplierRegistry = Depends(registry_dep),
    search: FlightSearchService = Depends(flight_service),
) -> FlightBookingService:
    return FlightBookingService(session, registry, search)


def _flight_view(booking) -> dict:
    from backend.booking.state_machine import BookingState, is_confirmed_state

    state = BookingState(booking.status)
    item = booking.items[0] if booking.items else None
    return {
        "reference": booking.reference,
        "status": booking.status,
        # never say 예약 확정 without a real supplier PNR (Section 9)
        "is_confirmed": is_confirmed_state(state) and bool(booking.supplier_booking_id),
        "supplier_booking_id": booking.supplier_booking_id,
        "source": booking.source,
        "currency": booking.currency,
        "total_price": str(booking.customer_price) if booking.customer_price is not None else None,
        "ticketing_deadline": booking.ticketing_deadline.isoformat() if booking.ticketing_deadline else None,
        "documents": booking.metadata_json.get("documents", []),
        "title": item.title if item else None,
        "segments": (item.payload or {}).get("segments", []) if item else [],
    }


@router.post("/book", status_code=status.HTTP_201_CREATED)
async def book_flight(
    body: BookFlightBody,
    idempotency_key: str = Header(..., alias="Idempotency-Key"),
    service: FlightBookingService = Depends(_flight_booking_service),
) -> dict:
    """Ticket a previously-searched offer via ShareValue (Section 7/9/18).

    `Idempotency-Key` is mandatory. The fare is revalidated immediately before
    ticketing — a price move parks the booking in PRICE_CHANGED rather than
    silently ticketing at the old fare.
    """
    cmd = BookFlightCommand(
        offer=body.offer,
        passengers=body.passengers,
        idempotency_key=idempotency_key,
        contact_email=body.contact_email,
    )
    try:
        booking = await service.book(cmd)
    except IdempotencyConflict as exc:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "idempotency key reused with a different request"
        ) from exc
    return _flight_view(booking)


@router.get("/bookings/{reference}")
async def get_flight_booking(
    reference: str, service: FlightBookingService = Depends(_flight_booking_service)
) -> dict:
    booking = await service.get(reference)
    if booking is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "booking not found")
    return _flight_view(booking)
