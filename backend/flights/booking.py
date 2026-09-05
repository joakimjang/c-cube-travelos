"""FlightBookingService — books a previously-searched `FlightOffer` (§7/9/18).

Flight has its own pipeline: the ShareValue adapter's `create_flight_booking`
takes the concrete offer (segments, fare, ticketing deadline), not a generic
product_id, and repricing is `reprice_flight`, not the commercial engine. This
mirrors `BookingService`'s guarantees along that pipeline:

  * `idempotency_key` mandatory — a replay returns the stored booking
  * the fare is revalidated immediately before ticketing; a change parks the
    booking in PRICE_CHANGED, never silently re-booked at the old price
  * `status` only reaches CONFIRMED/TICKETED once a supplier PNR exists
  * every transition is written to `booking_events`
"""

from __future__ import annotations

import hashlib
import json
import secrets
from dataclasses import dataclass
from typing import cast

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.booking.state_machine import BookingState, InvalidTransition, assert_transition
from backend.core.correlation import get_correlation_id
from backend.core.logging import get_logger
from backend.flights.service import FlightSearchService
from backend.suppliers.registry import SupplierRegistry
from database.models import Booking, BookingEvent, BookingItem, BookingPassenger, IdempotencyKey
from integrations.base.air_adapter import AirSupplierAdapter
from integrations.base.errors import SupplierError, SupplierPriceChangedError
from integrations.base.models import BookingRequest as SupplierBookingRequest
from integrations.base.models import FlightOffer, Passenger, ProductType

log = get_logger("flights.booking")
_IDEMPOTENCY_SCOPE = "flight.booking"


@dataclass
class BookFlightCommand:
    offer: FlightOffer
    passengers: list[Passenger]
    idempotency_key: str
    contact_email: str | None = None
    channel: str = "companion"

    def fingerprint(self) -> str:
        payload = {
            "offer_id": self.offer.offer_id,
            "source": self.offer.source.value,
            "passenger_count": len(self.passengers),
        }
        return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


class IdempotencyConflict(Exception):
    """Same key, different request body."""


class FlightBookingService:
    def __init__(
        self, session: AsyncSession, registry: SupplierRegistry, search: FlightSearchService
    ) -> None:
        self._session = session
        self._registry = registry
        self._search = search

    async def book(self, cmd: BookFlightCommand) -> Booking:
        existing = await self._session.scalar(
            select(IdempotencyKey).where(
                IdempotencyKey.scope == _IDEMPOTENCY_SCOPE,
                IdempotencyKey.key == cmd.idempotency_key,
            )
        )
        if existing is not None:
            if existing.request_fingerprint != cmd.fingerprint():
                raise IdempotencyConflict(cmd.idempotency_key)
            if existing.response and existing.response.get("booking_id"):
                booking = await self._session.get(Booking, existing.response["booking_id"])
                if booking is not None:
                    log.info("flight_booking_idempotent_replay", key=cmd.idempotency_key)
                    return booking

        idem = existing or IdempotencyKey(
            scope=_IDEMPOTENCY_SCOPE,
            key=cmd.idempotency_key,
            request_fingerprint=cmd.fingerprint(),
            status="in_progress",
        )
        self._session.add(idem)
        await self._session.flush()

        offer = cmd.offer
        route = (
            f"{offer.segments[0].origin}→{offer.segments[-1].destination}"
            if offer.segments
            else offer.validating_carrier
        )
        booking = Booking(
            reference="CCB-" + secrets.token_hex(5).upper(),
            channel=cmd.channel,
            status=BookingState.DRAFT.value,
            source=offer.source.value,
            currency=offer.currency,
            customer_email=cmd.contact_email,
            idempotency_key=cmd.idempotency_key,
            customer_price=offer.total_price,
        )
        booking.items.append(
            BookingItem(
                product_id=offer.offer_id,
                product_type=ProductType.FLIGHT.value,
                title=f"{offer.validating_carrier} · {route}",
                quantity=len(cmd.passengers) or 1,
                unit_price=offer.total_price,
                payload={
                    "segments": [s.model_dump(mode="json") for s in offer.segments],
                    "fare_family": offer.fare_family,
                },
            )
        )
        for p in cmd.passengers:
            booking.passengers.append(
                BookingPassenger(
                    first_name=p.first_name,
                    last_name=p.last_name,
                    is_lead=p.is_lead,
                    payload=p.model_dump(exclude_none=True),
                )
            )
        booking.events.append(
            BookingEvent(
                to_state=BookingState.DRAFT.value, correlation_id=get_correlation_id(), detail="created"
            )
        )
        self._session.add(booking)
        await self._session.flush()

        try:
            await self._run(booking, cmd)
        except SupplierPriceChangedError as exc:
            await self._safe_transition(booking, BookingState.PRICE_CHANGED, detail=str(exc))
        except SupplierError as exc:
            await self._safe_transition(booking, BookingState.BOOKING_FAILED, detail=str(exc))
            log.warning("flight_booking_supplier_error", reference=booking.reference, code=exc.code)

        idem.status = "done"
        idem.response = {"booking_id": booking.id, "status": booking.status}
        await self._session.flush()
        return booking

    async def _run(self, booking: Booking, cmd: BookFlightCommand) -> None:
        await self._transition(booking, BookingState.PRICE_CHECK)
        # revalidate() raises SupplierPriceChangedError if the fare moved — a
        # stale fare is never silently re-booked (Section 7)
        fresh = await self._search.revalidate(cmd.offer)
        booking.customer_price = fresh.total_price
        booking.supplier_fare_timestamp = fresh.fare_timestamp
        await self._transition(booking, BookingState.AVAILABLE, detail="fare revalidated")
        await self._transition(booking, BookingState.BOOKING_PENDING)

        if not cmd.passengers:
            raise SupplierError(
                "passengers required for PNR", supplier=fresh.source.value, code="passengers_required"
            )

        adapter = cast(AirSupplierAdapter, self._registry.require(fresh.source))
        resp = await adapter.create_flight_booking(
            fresh,
            SupplierBookingRequest(
                product_id=fresh.offer_id,
                source=fresh.source,
                passengers=cmd.passengers,
                expected_amount=fresh.total_price,
                currency=fresh.currency,
                idempotency_key=cmd.idempotency_key,
                contact_email=cmd.contact_email,
            ),
        )
        if not resp.confirmed or not resp.supplier_booking_id:
            raise SupplierError(
                f"supplier returned unconfirmed booking ({resp.status})",
                supplier=fresh.source.value,
                code="supplier_booking_failed",
            )

        booking.supplier_booking_id = resp.supplier_booking_id
        booking.ticketing_deadline = resp.ticketing_deadline
        if resp.documents:
            booking.metadata_json = {**booking.metadata_json, "documents": resp.documents}

        await self._transition(
            booking, BookingState.CONFIRMED, detail=f"supplier ref {resp.supplier_booking_id}"
        )
        if resp.status == "TICKETED":
            await self._transition(booking, BookingState.TICKETED, detail="e-ticket issued")

    async def _transition(
        self, booking: Booking, target: BookingState, *, detail: str | None = None
    ) -> None:
        current = BookingState(booking.status)
        assert_transition(current, target)
        booking.status = target.value
        booking.events.append(
            BookingEvent(
                from_state=current.value,
                to_state=target.value,
                correlation_id=get_correlation_id(),
                detail=detail,
            )
        )
        await self._session.flush()

    async def _safe_transition(
        self, booking: Booking, target: BookingState, *, detail: str | None
    ) -> None:
        try:
            await self._transition(booking, target, detail=detail)
        except InvalidTransition:
            from_state = booking.status
            booking.status = target.value
            booking.events.append(
                BookingEvent(
                    from_state=from_state,
                    to_state=target.value,
                    correlation_id=get_correlation_id(),
                    detail=detail,
                )
            )
            await self._session.flush()

    async def get(self, reference: str) -> Booking | None:
        return await self._session.scalar(select(Booking).where(Booking.reference == reference))
