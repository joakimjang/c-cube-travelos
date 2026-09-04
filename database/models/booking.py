from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database.models.base import Base, Timestamps, UUIDPrimaryKey
from database.models.types import JSONColumn


class Booking(UUIDPrimaryKey, Timestamps, Base):
    """C-Cube orchestration record. Owns the state machine (Section 9).

    `status` is a `BookingState` value. `supplier_booking_id` is only set once a
    real supplier confirmation exists — the API must never show "예약 확정"
    without it (Section 9).
    """

    __tablename__ = "bookings"

    reference: Mapped[str] = mapped_column(String(24), unique=True, index=True)
    channel: Mapped[str] = mapped_column(String(24), default="companion")
    status: Mapped[str] = mapped_column(String(32), default="DRAFT", index=True)

    source: Mapped[str] = mapped_column(String(32), index=True)
    supplier_booking_id: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)

    customer_email: Mapped[str | None] = mapped_column(String(256), nullable=True)
    currency: Mapped[str] = mapped_column(String(3), default="USD")

    # --- commercial breakdown retained per booking (Section 10) ---------- #
    supplier_price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    customer_price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    discount: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0"))
    commission: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0"))
    markup: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0"))
    service_fee: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0"))
    tax: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0"))
    payment_fee: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0"))
    net_revenue: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    gross_margin: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)

    idempotency_key: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    ticketing_deadline: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    supplier_fare_timestamp: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    metadata_json: Mapped[dict] = mapped_column(JSONColumn, default=dict)

    # selectin: these collections are small and always rendered with the booking,
    # and async SQLAlchemy forbids implicit lazy loads.
    items: Mapped[list[BookingItem]] = relationship(
        back_populates="booking", cascade="all, delete-orphan", lazy="selectin"
    )
    passengers: Mapped[list[BookingPassenger]] = relationship(
        back_populates="booking", cascade="all, delete-orphan", lazy="selectin"
    )
    events: Mapped[list[BookingEvent]] = relationship(
        back_populates="booking",
        cascade="all, delete-orphan",
        order_by="BookingEvent.created_at",
        lazy="selectin",
    )


class BookingItem(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "booking_items"

    booking_id: Mapped[str] = mapped_column(ForeignKey("bookings.id", ondelete="CASCADE"))
    product_id: Mapped[str] = mapped_column(String(128))
    product_type: Mapped[str] = mapped_column(String(24))
    title: Mapped[str] = mapped_column(String(512))
    travel_date: Mapped[str | None] = mapped_column(String(32), nullable=True)
    quantity: Mapped[int] = mapped_column(default=1)
    unit_price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    payload: Mapped[dict] = mapped_column(JSONColumn, default=dict)

    booking: Mapped[Booking] = relationship(back_populates="items")


class BookingPassenger(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "booking_passengers"

    booking_id: Mapped[str] = mapped_column(ForeignKey("bookings.id", ondelete="CASCADE"))
    first_name: Mapped[str] = mapped_column(String(128))
    last_name: Mapped[str] = mapped_column(String(128))
    is_lead: Mapped[bool] = mapped_column(default=False)
    # PII minimisation: DOB / passport stored only when the supplier requires it.
    payload: Mapped[dict] = mapped_column(JSONColumn, default=dict)

    booking: Mapped[Booking] = relationship(back_populates="passengers")


class BookingEvent(UUIDPrimaryKey, Timestamps, Base):
    """Immutable audit trail of every state transition (Section 7 / 18)."""

    __tablename__ = "booking_events"

    booking_id: Mapped[str] = mapped_column(ForeignKey("bookings.id", ondelete="CASCADE"))
    from_state: Mapped[str | None] = mapped_column(String(32), nullable=True)
    to_state: Mapped[str] = mapped_column(String(32))
    actor: Mapped[str] = mapped_column(String(64), default="system")
    correlation_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    detail: Mapped[str | None] = mapped_column(Text, nullable=True)

    booking: Mapped[Booking] = relationship(back_populates="events")
