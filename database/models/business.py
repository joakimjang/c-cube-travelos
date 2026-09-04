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

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Numeric, String, Text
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
    #: white-label config for this account's hosted site — ShareValue 홈페이지 관리
    #: {logo_url, primary_color, terms, notice, faq: [{q, a}]}
    white_label: Mapped[dict] = mapped_column(JSONColumn, default=dict)

    requests: Mapped[list[TravelRequest]] = relationship(
        back_populates="company", cascade="all, delete-orphan", lazy="selectin"
    )
    inquiries: Mapped[list[Inquiry]] = relationship(
        back_populates="company", cascade="all, delete-orphan", lazy="selectin"
    )
    ledger_entries: Mapped[list[LedgerEntry]] = relationship(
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
    change_requests: Mapped[list[ChangeRequest]] = relationship(
        back_populates="proposal", cascade="all, delete-orphan", lazy="selectin"
    )
    documents: Mapped[list[Document]] = relationship(
        back_populates="proposal", cascade="all, delete-orphan", lazy="selectin"
    )
    insurance_enrolments: Mapped[list[InsuranceEnrolment]] = relationship(
        back_populates="proposal", cascade="all, delete-orphan", lazy="selectin"
    )


# --------------------------------------------------------------------------- #
# Operations / back-office — ShareValue Smart BM module groups
# (docs/supplier-analysis/sharevalue.md "Smart BM — back office / ERP module map")
# --------------------------------------------------------------------------- #
class ChangeRequest(UUIDPrimaryKey, Timestamps, Base):
    """예약・판매관리 · 변경요청 관리 — a first-class flow, distinct from cancel
    (synthesis §A5). Priced, then approved or rejected; the booking re-confirms."""

    __tablename__ = "change_requests"

    proposal_id: Mapped[str] = mapped_column(ForeignKey("proposals.id", ondelete="CASCADE"))
    quote_item_id: Mapped[str | None] = mapped_column(
        ForeignKey("quote_items.id", ondelete="SET NULL"), nullable=True
    )
    reference: Mapped[str] = mapped_column(String(24), unique=True, index=True)
    kind: Mapped[str] = mapped_column(String(16))  # DATE | PAX | PRODUCT | OTHER
    #: REQUESTED → PRICED → APPROVED | REJECTED  (APPROVED → APPLIED)
    status: Mapped[str] = mapped_column(String(16), default="REQUESTED", index=True)
    detail: Mapped[str | None] = mapped_column(Text, nullable=True)
    price_delta: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0"))
    currency: Mapped[str] = mapped_column(String(3), default="USD")
    resolution_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    priced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    proposal: Mapped[Proposal] = relationship(back_populates="change_requests")


class Inquiry(UUIDPrimaryKey, Timestamps, Base):
    """예약・판매관리 · 고객문의 및 답변 — a one-round Q&A thread from a client."""

    __tablename__ = "inquiries"

    company_id: Mapped[str] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"))
    request_id: Mapped[str | None] = mapped_column(
        ForeignKey("travel_requests.id", ondelete="SET NULL"), nullable=True
    )
    reference: Mapped[str] = mapped_column(String(24), unique=True, index=True)
    subject: Mapped[str] = mapped_column(String(256))
    body: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(16), default="OPEN", index=True)  # OPEN|ANSWERED|CLOSED
    answer: Mapped[str | None] = mapped_column(Text, nullable=True)
    answered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    company: Mapped[Company] = relationship(back_populates="inquiries")


class LedgerEntry(UUIDPrimaryKey, Timestamps, Base):
    """정산/마감 · PG 결제·입출금 · 미수 · 지급 커미션 — one money-movement row.

    `direction` IN = money owed to / received by C-Cube; OUT = money C-Cube
    owes / pays. `status` PENDING rows are 미수(IN) / 미지급(OUT)."""

    __tablename__ = "ledger_entries"

    company_id: Mapped[str] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"))
    proposal_id: Mapped[str | None] = mapped_column(
        ForeignKey("proposals.id", ondelete="SET NULL"), nullable=True
    )
    reference: Mapped[str] = mapped_column(String(24), unique=True, index=True)
    #: DEPOSIT | BALANCE | REFUND | SUPPLIER_PAYMENT | COMMISSION
    kind: Mapped[str] = mapped_column(String(20), index=True)
    direction: Mapped[str] = mapped_column(String(3))  # IN | OUT
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    currency: Mapped[str] = mapped_column(String(3), default="USD")
    #: PG_CARD | PG_VBANK | BANK_TRANSFER | OFFLINE
    method: Mapped[str] = mapped_column(String(16), default="PG_CARD")
    status: Mapped[str] = mapped_column(String(12), default="PENDING", index=True)  # PENDING|COMPLETED|FAILED
    settled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    memo: Mapped[str | None] = mapped_column(String(256), nullable=True)

    company: Mapped[Company] = relationship(back_populates="ledger_entries")


class Document(UUIDPrimaryKey, Timestamps, Base):
    """여행상품 판매관리 · 인보이스·일정표 발송 — a generated document for a proposal."""

    __tablename__ = "business_documents"

    proposal_id: Mapped[str] = mapped_column(ForeignKey("proposals.id", ondelete="CASCADE"))
    reference: Mapped[str] = mapped_column(String(24), unique=True, index=True)
    kind: Mapped[str] = mapped_column(String(16), index=True)  # INVOICE | ITINERARY | VOUCHER
    status: Mapped[str] = mapped_column(String(12), default="DRAFT")  # DRAFT | SENT
    channel: Mapped[str | None] = mapped_column(String(16), nullable=True)  # EMAIL | KAKAO | LINK
    payload: Mapped[dict] = mapped_column(JSONColumn, default=dict)  # rendered content
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    proposal: Mapped[Proposal] = relationship(back_populates="documents")


class InsuranceEnrolment(UUIDPrimaryKey, Timestamps, Base):
    """여행상품 판매관리 · 여행자 보험 가입 관리 — one traveller's policy (scaffold)."""

    __tablename__ = "insurance_enrolments"

    proposal_id: Mapped[str] = mapped_column(ForeignKey("proposals.id", ondelete="CASCADE"))
    reference: Mapped[str] = mapped_column(String(24), unique=True, index=True)
    traveller_name: Mapped[str] = mapped_column(String(128))
    plan: Mapped[str] = mapped_column(String(32), default="STANDARD")
    premium: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0"))
    currency: Mapped[str] = mapped_column(String(3), default="USD")
    policy_no: Mapped[str | None] = mapped_column(String(32), nullable=True)
    status: Mapped[str] = mapped_column(String(12), default="ENROLLED")  # ENROLLED | ISSUED | CANCELLED

    proposal: Mapped[Proposal] = relationship(back_populates="insurance_enrolments")


class MessageTemplate(UUIDPrimaryKey, Timestamps, Base):
    """운임·메시지 · 카카오 알림톡 / 이메일 템플릿 — a config surface, not a sender."""

    __tablename__ = "message_templates"

    company_id: Mapped[str | None] = mapped_column(
        ForeignKey("companies.id", ondelete="CASCADE"), nullable=True
    )
    code: Mapped[str] = mapped_column(String(48), index=True)  # e.g. quote_ready, booking_confirmed
    channel: Mapped[str] = mapped_column(String(16), default="EMAIL")  # EMAIL | KAKAO_ALIMTALK | SMS
    subject: Mapped[str | None] = mapped_column(String(200), nullable=True)
    body: Mapped[str] = mapped_column(Text)  # may contain {placeholder} tokens
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
