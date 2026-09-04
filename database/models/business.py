"""C-Cube Business (B2B) persistence models.

Covers the §16 B2B entities: companies, requests, quotes + quote_items,
proposals. Workflow (spec §14):

    Request → (AI analysis) → Search → Quote → Proposal → Approval → Booking
            → Payment → Operation → Settlement

Module surface mirrors ShareValue Smart BM (docs/supplier-analysis/synthesis.md §C2).
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Date, DateTime, ForeignKey, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database.models.base import Base, Timestamps, UUIDPrimaryKey
from database.models.types import JSONColumn


class Company(UUIDPrimaryKey, Timestamps, Base):
    """Corporate client / 거래처 (ShareValue: 온라인 거래처 회원)."""

    __tablename__ = "companies"

    name: Mapped[str] = mapped_column(String(256), index=True)
    account_code: Mapped[str | None] = mapped_column(String(32), unique=True, nullable=True)
    contact_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    contact_email: Mapped[str | None] = mapped_column(String(256), nullable=True)
    #: negotiated markup / net-fare context per account (spec §10 / §C2)
    commercial_terms: Mapped[dict] = mapped_column(JSONColumn, default=dict)
    #: per-account fare overrides {source: {product_type: pct}} — ShareValue 거래처별 운임
    fare_overrides: Mapped[dict] = mapped_column(JSONColumn, default=dict)

    requests: Mapped[list[TravelRequest]] = relationship(
        back_populates="company", cascade="all, delete-orphan", lazy="selectin"
    )


class TravelRequest(UUIDPrimaryKey, Timestamps, Base):
    """A corporate client's brief. AI requirement analysis writes `analysis`."""

    __tablename__ = "travel_requests"

    company_id: Mapped[str] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"))
    reference: Mapped[str] = mapped_column(String(24), unique=True, index=True)
    title: Mapped[str] = mapped_column(String(256))
    status: Mapped[str] = mapped_column(String(24), default="NEW", index=True)
    # NEW → ANALYSED → QUOTED → PROPOSED → APPROVED → BOOKED → OPERATING → SETTLED
    destination: Mapped[str | None] = mapped_column(String(128), nullable=True)
    country: Mapped[str | None] = mapped_column(String(64), nullable=True)
    start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    pax: Mapped[int] = mapped_column(default=1)
    brief: Mapped[str | None] = mapped_column(Text, nullable=True)
    analysis: Mapped[dict] = mapped_column(JSONColumn, default=dict)

    company: Mapped[Company] = relationship(back_populates="requests")
    quotes: Mapped[list[Quote]] = relationship(
        back_populates="request", cascade="all, delete-orphan", lazy="selectin"
    )


class Quote(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "quotes"

    request_id: Mapped[str] = mapped_column(ForeignKey("travel_requests.id", ondelete="CASCADE"))
    reference: Mapped[str] = mapped_column(String(24), unique=True, index=True)
    version: Mapped[int] = mapped_column(default=1)
    status: Mapped[str] = mapped_column(String(24), default="DRAFT")  # DRAFT|SENT|APPROVED|REJECTED
    currency: Mapped[str] = mapped_column(String(3), default="USD")

    supplier_total: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0"))
    customer_total: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0"))
    margin_total: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0"))
    valid_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    request: Mapped[TravelRequest] = relationship(back_populates="quotes")
    items: Mapped[list[QuoteItem]] = relationship(
        back_populates="quote", cascade="all, delete-orphan", lazy="selectin",
        order_by="QuoteItem.day",
    )
    proposal: Mapped[Proposal | None] = relationship(
        back_populates="quote", cascade="all, delete-orphan", uselist=False, lazy="selectin"
    )


class QuoteItem(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "quote_items"

    quote_id: Mapped[str] = mapped_column(ForeignKey("quotes.id", ondelete="CASCADE"))
    day: Mapped[int] = mapped_column(default=1)
    product_id: Mapped[str] = mapped_column(String(128))
    source: Mapped[str] = mapped_column(String(32))
    product_type: Mapped[str] = mapped_column(String(24))
    title: Mapped[str] = mapped_column(String(512))
    quantity: Mapped[int] = mapped_column(default=1)

    supplier_price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    customer_price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    margin: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    commercial: Mapped[dict] = mapped_column(JSONColumn, default=dict)
    #: set once this line is booked (spec §9)
    booking_reference: Mapped[str | None] = mapped_column(String(24), nullable=True)

    quote: Mapped[Quote] = relationship(back_populates="items")


class Proposal(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "proposals"

    quote_id: Mapped[str] = mapped_column(ForeignKey("quotes.id", ondelete="CASCADE"), unique=True)
    reference: Mapped[str] = mapped_column(String(24), unique=True, index=True)
    status: Mapped[str] = mapped_column(String(24), default="DRAFT")  # DRAFT|SENT|APPROVED|REJECTED
    narrative: Mapped[str | None] = mapped_column(Text, nullable=True)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    quote: Mapped[Quote] = relationship(back_populates="proposal")
