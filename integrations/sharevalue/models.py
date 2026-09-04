"""Vendor response shapes for ShareValue Smart Booking.

TODO: VERIFY_EXTERNAL_API — assumptions only.
"""

from __future__ import annotations

from pydantic import BaseModel, Field


class SVSegment(BaseModel):
    carrier: str
    flightNo: str
    depAirport: str
    arrAirport: str
    depTime: str
    arrTime: str
    cabin: str = "Y"
    aircraft: str | None = None
    durationMin: int | None = None


class SVFareOffer(BaseModel):
    offerKey: str
    validatingCarrier: str
    segments: list[SVSegment]
    fareFamily: str | None = None
    currency: str = "USD"
    totalAmount: float
    baggagePieces: int | None = None
    lastTicketingDate: str | None = None
    refundable: bool = False
    changeable: bool = True


class SVSearchResponse(BaseModel):
    offers: list[SVFareOffer] = Field(default_factory=list)


class SVPnr(BaseModel):
    pnr: str
    status: str
    ticketNumbers: list[str] = Field(default_factory=list)
    totalAmount: float
    currency: str = "USD"
    lastTicketingDate: str | None = None
