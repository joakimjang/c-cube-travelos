from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

import pytest

from backend.booking.service import BookingService, CreateBookingCommand, IdempotencyConflict
from backend.booking.state_machine import BookingState
from backend.pricing.service import PricingService
from integrations.base.models import ProductType, SupplierSource

pytestmark = [pytest.mark.integration, pytest.mark.asyncio]


def _future_non_monday(days: int = 21) -> date:
    d = date.today() + timedelta(days=days)
    return d + timedelta(days=1) if d.weekday() == 0 else d


async def test_end_to_end_confirmed_booking(session_factory, mock_registry) -> None:
    async with session_factory() as s:
        svc = BookingService(s, mock_registry, PricingService(mock_registry))
        booking = await svc.create(
            CreateBookingCommand(
                source=SupplierSource.TRAVELSHOP,
                product_id="travelshop:TS-IST-001",
                product_type=ProductType.TOUR,
                title="Old City Istanbul",
                idempotency_key="bk-1",
                travellers=2,
                travel_date=_future_non_monday(),
            )
        )
        assert booking.status == BookingState.CONFIRMED.value
        assert booking.supplier_booking_id
        assert booking.customer_price and booking.customer_price > booking.supplier_price
        states = [e.to_state for e in booking.events]
        assert states[:5] == ["DRAFT", "PRICE_CHECK", "AVAILABLE", "BOOKING_PENDING", "CONFIRMED"]


async def test_idempotent_replay_returns_same_booking(session_factory, mock_registry) -> None:
    async with session_factory() as s:
        svc = BookingService(s, mock_registry, PricingService(mock_registry))
        cmd = CreateBookingCommand(
            source=SupplierSource.TRAVELSHOP,
            product_id="travelshop:TS-IST-002",
            product_type=ProductType.EXPERIENCE,
            title="Street food",
            idempotency_key="bk-repeat",
            travel_date=_future_non_monday(),
        )
        first = await svc.create(cmd)
        second = await svc.create(cmd)
        assert first.reference == second.reference


async def test_idempotency_conflict_on_different_body(session_factory, mock_registry) -> None:
    async with session_factory() as s:
        svc = BookingService(s, mock_registry, PricingService(mock_registry))
        base = {
            "source": SupplierSource.TRAVELSHOP,
            "product_id": "travelshop:TS-IST-003",
            "product_type": ProductType.ACTIVITY,
            "title": "Cruise",
            "idempotency_key": "bk-conflict",
            "travel_date": _future_non_monday(),
        }
        await svc.create(CreateBookingCommand(**base))
        with pytest.raises(IdempotencyConflict):
            await svc.create(CreateBookingCommand(**{**base, "travellers": 9}))


async def test_price_change_parks_booking(session_factory, mock_registry) -> None:
    async with session_factory() as s:
        svc = BookingService(s, mock_registry, PricingService(mock_registry))
        booking = await svc.create(
            CreateBookingCommand(
                source=SupplierSource.TRAVELSHOP,
                product_id="travelshop:TS-IST-001",
                product_type=ProductType.TOUR,
                title="Old City Istanbul",
                idempotency_key="bk-pricechange",
                travel_date=_future_non_monday(),
                expected_amount=Decimal("1.00"),  # nowhere near real price -> changed
            )
        )
        assert booking.status == BookingState.PRICE_CHANGED.value
        assert booking.supplier_booking_id is None


async def test_booking_against_capability_less_supplier_fails_cleanly(
    session_factory, mock_registry
) -> None:
    async with session_factory() as s:
        svc = BookingService(s, mock_registry, PricingService(mock_registry))
        booking = await svc.create(
            CreateBookingCommand(
                source=SupplierSource.MYREALTRIP,  # booking=False
                product_id="myrealtrip:MRT-SEL-1001",
                product_type=ProductType.TOUR,
                title="Seoul palace walk",
                idempotency_key="bk-mrt",
                travel_date=_future_non_monday(),
            )
        )
        assert booking.status == BookingState.BOOKING_FAILED.value
