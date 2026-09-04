from __future__ import annotations

from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, Header, HTTPException, status
from pydantic import BaseModel, Field

from backend.api.deps import booking_service
from backend.booking.service import BookingService, CreateBookingCommand
from backend.booking.state_machine import BookingState, is_confirmed_state
from integrations.base.models import Passenger, ProductType, SupplierSource

router = APIRouter(prefix="/bookings", tags=["bookings"])


class CreateBookingBody(BaseModel):
    source: SupplierSource
    product_id: str
    product_type: ProductType
    title: str
    travellers: int = Field(default=1, ge=1)
    travel_date: date | None = None
    currency: str = "USD"
    expected_amount: Decimal | None = Field(
        default=None, description="supplier total the customer last saw — triggers price re-check"
    )
    price_token: str | None = None
    passengers: list[Passenger] = Field(default_factory=list)
    customer_email: str | None = None
    channel: str = "companion"


def _view(booking) -> dict:
    state = BookingState(booking.status)
    return {
        "reference": booking.reference,
        "status": booking.status,
        # the rule from Section 9 — never say 확정 without a supplier reference
        "is_confirmed": is_confirmed_state(state) and bool(booking.supplier_booking_id),
        "supplier_booking_id": booking.supplier_booking_id,
        "source": booking.source,
        "currency": booking.currency,
        "commercial": {
            "supplier_price": _s(booking.supplier_price),
            "customer_price": _s(booking.customer_price),
            "markup": _s(booking.markup),
            "service_fee": _s(booking.service_fee),
            "discount": _s(booking.discount),
            "tax": _s(booking.tax),
            "commission": _s(booking.commission),
            "net_revenue": _s(booking.net_revenue),
            "gross_margin": _s(booking.gross_margin),
        },
        "events": [
            {"to": e.to_state, "from": e.from_state, "at": e.created_at.isoformat(), "detail": e.detail}
            for e in booking.events
        ],
    }


def _s(v) -> str | None:
    return None if v is None else str(v)


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_booking(
    body: CreateBookingBody,
    idempotency_key: str = Header(..., alias="Idempotency-Key"),
    service: BookingService = Depends(booking_service),
) -> dict:
    """Create a booking (Section 9). `Idempotency-Key` header is mandatory —
    replaying it returns the same booking, never a duplicate supplier call."""
    cmd = CreateBookingCommand(
        source=body.source,
        product_id=body.product_id,
        product_type=body.product_type,
        title=body.title,
        idempotency_key=idempotency_key,
        travellers=body.travellers,
        travel_date=body.travel_date,
        currency=body.currency,
        expected_amount=body.expected_amount,
        price_token=body.price_token,
        passengers=body.passengers or None,
        customer_email=body.customer_email,
        channel=body.channel,
    )
    booking = await service.create(cmd)
    return _view(booking)


@router.get("/{reference}")
async def get_booking(reference: str, service: BookingService = Depends(booking_service)) -> dict:
    booking = await service.get(reference)
    if booking is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "booking not found")
    return _view(booking)
