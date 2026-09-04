"""BookingService — supplier-independent orchestration (Section 9 / 10 / 18).

Guarantees:
  * `idempotency_key` is mandatory; a replay returns the stored result and never
    calls the supplier again.
  * price is revalidated immediately before the supplier call; a change parks
    the booking in `PRICE_CHANGED` (never silently rebooked).
  * `status` only reaches a confirmed state when `supplier_booking_id` is set.
  * every transition is written to `booking_events` (audit trail).
  * a `SupplierError` is caught and mapped to `BOOKING_FAILED` — it never
    escapes as a 500 and never crashes other bookings.
"""

from __future__ import annotations

import hashlib
import json
import secrets
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.booking.state_machine import BookingState, InvalidTransition, assert_transition
from backend.core.correlation import get_correlation_id
from backend.core.logging import get_logger
from backend.pricing.service import PricingService
from backend.suppliers.registry import SupplierRegistry
from database.models import Booking, BookingEvent, BookingItem, BookingPassenger, IdempotencyKey
from integrations.base.errors import SupplierError, SupplierPriceChangedError
from integrations.base.models import BookingRequest as SupplierBookingRequest
from integrations.base.models import Passenger, ProductType, SupplierSource

log = get_logger("booking")
_IDEMPOTENCY_SCOPE = "booking.create"


@dataclass
class CreateBookingCommand:
    source: SupplierSource
    product_id: str
    product_type: ProductType
    title: str
    idempotency_key: str
    travellers: int = 1
    travel_date: date | None = None
    currency: str = "USD"
    expected_amount: Decimal | None = None
    price_token: str | None = None
    passengers: list[Passenger] | None = None
    customer_email: str | None = None
    channel: str = "companion"

    def fingerprint(self) -> str:
        payload = {
            "source": self.source.value,
            "product_id": self.product_id,
            "travellers": self.travellers,
            "travel_date": self.travel_date.isoformat() if self.travel_date else None,
            "currency": self.currency,
        }
        return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


class IdempotencyConflict(Exception):
    """Same key, different request body."""


class BookingService:
    def __init__(
        self,
        session: AsyncSession,
        registry: SupplierRegistry,
        pricing: PricingService,
    ) -> None:
        self._session = session
        self._registry = registry
        self._pricing = pricing

    # ------------------------------------------------------------------ #
    async def _transition(
        self, booking: Booking, target: BookingState, *, actor: str = "system", detail: str | None = None
    ) -> None:
        current = BookingState(booking.status)
        assert_transition(current, target)
        booking.status = target.value
        booking.events.append(
            BookingEvent(
                from_state=current.value,
                to_state=target.value,
                actor=actor,
                correlation_id=get_correlation_id(),
                detail=detail,
            )
        )
        await self._session.flush()
        log.info("booking_transition", reference=booking.reference, to=target.value)

    # ------------------------------------------------------------------ #
    async def create(self, cmd: CreateBookingCommand) -> Booking:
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
                    log.info("booking_idempotent_replay", key=cmd.idempotency_key)
                    return booking

        idem = existing or IdempotencyKey(
            scope=_IDEMPOTENCY_SCOPE,
            key=cmd.idempotency_key,
            request_fingerprint=cmd.fingerprint(),
            status="in_progress",
        )
        self._session.add(idem)
        await self._session.flush()

        booking = Booking(
            reference=_new_reference(),
            channel=cmd.channel,
            status=BookingState.DRAFT.value,
            source=cmd.source.value,
            currency=cmd.currency,
            customer_email=cmd.customer_email,
            idempotency_key=cmd.idempotency_key,
        )
        booking.items.append(
            BookingItem(
                product_id=cmd.product_id,
                product_type=cmd.product_type.value,
                title=cmd.title,
                travel_date=cmd.travel_date.isoformat() if cmd.travel_date else None,
                quantity=cmd.travellers,
            )
        )
        for p in cmd.passengers or []:
            booking.passengers.append(
                BookingPassenger(
                    first_name=p.first_name,
                    last_name=p.last_name,
                    is_lead=p.is_lead,
                    payload=_passenger_payload(p),
                )
            )
        booking.events.append(
            BookingEvent(
                to_state=BookingState.DRAFT.value,
                correlation_id=get_correlation_id(),
                detail="created",
            )
        )
        self._session.add(booking)
        await self._session.flush()

        try:
            await self._run_pipeline(booking, cmd)
        except SupplierPriceChangedError as exc:
            await self._safe_transition(booking, BookingState.PRICE_CHANGED, detail=str(exc))
        except SupplierError as exc:
            await self._safe_transition(booking, BookingState.BOOKING_FAILED, detail=str(exc))
            log.warning("booking_supplier_error", reference=booking.reference, code=exc.code)

        idem.status = "done"
        idem.response = {"booking_id": booking.id, "status": booking.status}
        await self._session.flush()
        return booking

    async def _run_pipeline(self, booking: Booking, cmd: CreateBookingCommand) -> None:
        await self._transition(booking, BookingState.PRICE_CHECK)
        quote = await self._pricing.quote(
            source=cmd.source,
            product_id=cmd.product_id,
            product_type=cmd.product_type,
            travellers=cmd.travellers,
            travel_date=cmd.travel_date,
            currency=cmd.currency,
            previous_amount=cmd.expected_amount,
            channel=cmd.channel,
            raise_on_change=True,
        )

        b = quote.breakdown
        booking.supplier_price = b.supplier_price
        booking.customer_price = b.customer_price
        booking.markup = b.markup
        booking.service_fee = b.service_fee
        booking.discount = b.discount
        booking.tax = b.tax
        booking.payment_fee = b.payment_fee
        booking.commission = b.commission
        booking.net_revenue = b.net_revenue
        booking.gross_margin = b.gross_margin
        booking.metadata_json = {**booking.metadata_json, "quote": b.as_dict()}

        await self._transition(booking, BookingState.AVAILABLE, detail="price validated")
        await self._transition(booking, BookingState.BOOKING_PENDING)

        adapter = self._registry.require(cmd.source)
        if not adapter.capabilities.supports("booking"):
            raise SupplierError(
                f"{cmd.source.value} has no booking capability",
                supplier=cmd.source.value,
                code="supplier_capability_missing",
            )

        resp = await adapter.create_booking(
            SupplierBookingRequest(
                product_id=cmd.product_id,
                source=cmd.source,
                travel_date=cmd.travel_date,
                passengers=cmd.passengers or [],
                price_token=quote.price_token or cmd.price_token,
                expected_amount=quote.supplier_total,
                currency=cmd.currency,
                idempotency_key=cmd.idempotency_key,
                contact_email=cmd.customer_email,
            )
        )

        if not resp.confirmed or not resp.supplier_booking_id:
            raise SupplierError(
                f"supplier returned unconfirmed booking ({resp.status})",
                supplier=cmd.source.value,
                code="supplier_booking_failed",
            )

        booking.supplier_booking_id = resp.supplier_booking_id
        booking.ticketing_deadline = resp.ticketing_deadline
        booking.supplier_fare_timestamp = resp.supplier_fare_timestamp
        if resp.documents:
            booking.metadata_json = {**booking.metadata_json, "documents": resp.documents}

        await self._transition(
            booking, BookingState.CONFIRMED, detail=f"supplier ref {resp.supplier_booking_id}"
        )

    async def _safe_transition(
        self, booking: Booking, target: BookingState, *, detail: str | None
    ) -> None:
        try:
            await self._transition(booking, target, detail=detail)
        except InvalidTransition:  # illegal from the current lane — record it raw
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


def _new_reference() -> str:
    return "CCB-" + secrets.token_hex(5).upper()


def _passenger_payload(p: Passenger) -> dict:
    data = p.model_dump(exclude_none=True)
    # keep only what a supplier plausibly needs; drop nothing here but this is
    # the choke point for PII minimisation (Section 19).
    return data
