"""ShareValue vendor models -> C-Cube canonical flight models."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

from integrations.base.models import (
    BaggageAllowance,
    CabinClass,
    FlightOffer,
    FlightSegment,
    SupplierCapabilitiesRef,
    SupplierSource,
)
from integrations.sharevalue.models import SVFareOffer, SVSegment

_CABIN_MAP = {
    "Y": CabinClass.ECONOMY,
    "W": CabinClass.PREMIUM_ECONOMY,
    "C": CabinClass.BUSINESS,
    "J": CabinClass.BUSINESS,
    "F": CabinClass.FIRST,
}


def _dt(value: str) -> datetime:
    parsed = datetime.fromisoformat(value)
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


def to_segment(v: SVSegment) -> FlightSegment:
    dep, arr = _dt(v.depTime), _dt(v.arrTime)
    return FlightSegment(
        carrier=v.carrier,
        flight_number=v.flightNo,
        origin=v.depAirport,
        destination=v.arrAirport,
        departure_time=dep,
        arrival_time=arr,
        cabin=_CABIN_MAP.get(v.cabin.upper(), CabinClass.ECONOMY),
        aircraft=v.aircraft,
        duration_minutes=v.durationMin or int((arr - dep).total_seconds() // 60),
    )


def to_offer(v: SVFareOffer, *, supports_ticketing: bool) -> FlightOffer:
    return FlightOffer(
        source=SupplierSource.SHAREVALUE,
        offer_id=v.offerKey,
        validating_carrier=v.validatingCarrier,
        segments=[to_segment(s) for s in v.segments],
        baggage=BaggageAllowance(checked_pieces=v.baggagePieces),
        fare_family=v.fareFamily,
        rules={"refundable": v.refundable, "changeable": v.changeable},
        currency=v.currency,
        total_price=Decimal(str(v.totalAmount)),
        ticketing_deadline=_dt(v.lastTicketingDate) if v.lastTicketingDate else None,
        fare_timestamp=datetime.now(UTC),
        booking_capabilities=SupplierCapabilitiesRef(
            can_book=True,
            can_ticket=supports_ticketing,
            can_void=supports_ticketing,
            can_refund=v.refundable,
            deep_link_only=False,
        ),
    )
