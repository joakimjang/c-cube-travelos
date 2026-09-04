"""C-Cube SITE / DMC (incentive + inbound) persistence models (spec §15).

Workflow:

    Corporate Client → RFP → Objective analysis → AI program design
      → Hotel / Transport / Event / Dining / Experience / Guide / VIP
      → Quotation → Proposal → Contract → Group Booking
      → Operation / On-site → Post-trip Report

Reuses `Company` from `database.models.business` as the corporate client
(거래처). The charter / group-block / passenger-list shapes mirror ShareValue's
전세기·단체 module (docs/supplier-analysis/synthesis.md §C3).
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database.models.base import Base, Timestamps, UUIDPrimaryKey
from database.models.types import JSONColumn


class SiteRFP(UUIDPrimaryKey, Timestamps, Base):
    """A corporate client's incentive / event brief."""

    __tablename__ = "site_rfps"

    company_id: Mapped[str] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"))
    reference: Mapped[str] = mapped_column(String(24), unique=True, index=True)
    title: Mapped[str] = mapped_column(String(256))
    #: INCENTIVE | CONFERENCE | PRODUCT_LAUNCH | KICKOFF | OTHER
    objective: Mapped[str] = mapped_column(String(20), default="INCENTIVE")
    #: NEW → ANALYSED → DESIGNING → QUOTED → PROPOSED → CONTRACTED → OPERATING → CLOSED
    status: Mapped[str] = mapped_column(String(16), default="NEW", index=True)
    destination: Mapped[str | None] = mapped_column(String(128), nullable=True)
    country: Mapped[str | None] = mapped_column(String(64), nullable=True)
    pax: Mapped[int] = mapped_column(default=1)
    arrival_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    departure_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    budget_per_pax: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    currency: Mapped[str] = mapped_column(String(3), default="USD")
    brief: Mapped[str | None] = mapped_column(Text, nullable=True)
    analysis: Mapped[dict] = mapped_column(JSONColumn, default=dict)

    programs: Mapped[list[Program]] = relationship(
        back_populates="rfp", cascade="all, delete-orphan", lazy="selectin"
    )


class Program(UUIDPrimaryKey, Timestamps, Base):
    """The designed program for an RFP — the SITE analogue of a B2B Quote."""

    __tablename__ = "site_programs"

    rfp_id: Mapped[str] = mapped_column(ForeignKey("site_rfps.id", ondelete="CASCADE"))
    reference: Mapped[str] = mapped_column(String(24), unique=True, index=True)
    version: Mapped[int] = mapped_column(default=1)
    #: DRAFT → COSTED → PROPOSED → CONTRACTED
    status: Mapped[str] = mapped_column(String(16), default="DRAFT")
    narrative: Mapped[str | None] = mapped_column(Text, nullable=True)
    days: Mapped[int] = mapped_column(default=3)
    cost_total: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0"))
    price_total: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0"))
    margin_total: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0"))
    currency: Mapped[str] = mapped_column(String(3), default="USD")
    contract_signed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    rfp: Mapped[SiteRFP] = relationship(back_populates="programs")
    components: Mapped[list[ProgramComponent]] = relationship(
        back_populates="program", cascade="all, delete-orphan", lazy="selectin",
        order_by="ProgramComponent.day",
    )
    blocks: Mapped[list[GroupBlock]] = relationship(
        back_populates="program", cascade="all, delete-orphan", lazy="selectin"
    )
    participants: Mapped[list[GroupParticipant]] = relationship(
        back_populates="program", cascade="all, delete-orphan", lazy="selectin"
    )
    contracts: Mapped[list[SupplierContract]] = relationship(
        back_populates="program", cascade="all, delete-orphan", lazy="selectin"
    )
    tasks: Mapped[list[OnsiteTask]] = relationship(
        back_populates="program", cascade="all, delete-orphan", lazy="selectin"
    )
    report: Mapped[PostTripReport | None] = relationship(
        back_populates="program", cascade="all, delete-orphan", uselist=False, lazy="selectin"
    )


class ProgramComponent(UUIDPrimaryKey, Timestamps, Base):
    """One line of a program: HOTEL / TRANSPORT / EVENT / DINING / EXPERIENCE /
    GUIDE / VIP / FLIGHT. `source` is a supplier source or 'direct'."""

    __tablename__ = "site_program_components"

    program_id: Mapped[str] = mapped_column(ForeignKey("site_programs.id", ondelete="CASCADE"))
    day: Mapped[int] = mapped_column(default=1)
    category: Mapped[str] = mapped_column(String(16), index=True)
    title: Mapped[str] = mapped_column(String(512))
    source: Mapped[str] = mapped_column(String(32), default="direct")
    product_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    product_type: Mapped[str | None] = mapped_column(String(24), nullable=True)
    pax: Mapped[int] = mapped_column(default=1)
    unit_cost: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    unit_price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    margin: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    commercial: Mapped[dict] = mapped_column(JSONColumn, default=dict)
    supplier_contract_id: Mapped[str | None] = mapped_column(
        ForeignKey("site_supplier_contracts.id", ondelete="SET NULL"), nullable=True
    )
    booking_reference: Mapped[str | None] = mapped_column(String(24), nullable=True)

    program: Mapped[Program] = relationship(back_populates="components")


class GroupBlock(UUIDPrimaryKey, Timestamps, Base):
    """Hotel block / flight manifest / coach hold — ShareValue 거래처 블록."""

    __tablename__ = "site_group_blocks"

    program_id: Mapped[str] = mapped_column(ForeignKey("site_programs.id", ondelete="CASCADE"))
    reference: Mapped[str] = mapped_column(String(24), unique=True, index=True)
    kind: Mapped[str] = mapped_column(String(20))  # HOTEL_BLOCK | FLIGHT_MANIFEST | COACH
    detail: Mapped[dict] = mapped_column(JSONColumn, default=dict)
    held: Mapped[int] = mapped_column(default=0)
    confirmed: Mapped[bool] = mapped_column(Boolean, default=False)

    program: Mapped[Program] = relationship(back_populates="blocks")


class GroupParticipant(UUIDPrimaryKey, Timestamps, Base):
    """One traveller on the program — rooming list + flight manifest + VIP +
    emergency contact in one row (ShareValue 판매 탑승자목록)."""

    __tablename__ = "site_group_participants"

    program_id: Mapped[str] = mapped_column(ForeignKey("site_programs.id", ondelete="CASCADE"))
    full_name: Mapped[str] = mapped_column(String(128))
    role: Mapped[str] = mapped_column(String(12), default="DELEGATE")  # DELEGATE|VIP|STAFF|SPEAKER
    room_type: Mapped[str | None] = mapped_column(String(24), nullable=True)
    room_share_with: Mapped[str | None] = mapped_column(String(128), nullable=True)
    flight_in: Mapped[str | None] = mapped_column(String(64), nullable=True)
    flight_out: Mapped[str | None] = mapped_column(String(64), nullable=True)
    dietary: Mapped[str | None] = mapped_column(String(64), nullable=True)
    passport_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    emergency_contact: Mapped[str | None] = mapped_column(String(128), nullable=True)
    notes: Mapped[str | None] = mapped_column(String(256), nullable=True)

    program: Mapped[Program] = relationship(back_populates="participants")


class SupplierContract(UUIDPrimaryKey, Timestamps, Base):
    """A per-supplier contract for the program — 공급사 계약 (deposit + balance)."""

    __tablename__ = "site_supplier_contracts"

    program_id: Mapped[str] = mapped_column(ForeignKey("site_programs.id", ondelete="CASCADE"))
    reference: Mapped[str] = mapped_column(String(24), unique=True, index=True)
    supplier_name: Mapped[str] = mapped_column(String(128))
    category: Mapped[str] = mapped_column(String(16))
    currency: Mapped[str] = mapped_column(String(3), default="USD")
    total_cost: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0"))
    deposit_due: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0"))
    balance_due: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0"))
    status: Mapped[str] = mapped_column(String(12), default="DRAFT")  # DRAFT|SENT|SIGNED|PAID
    signed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    program: Mapped[Program] = relationship(back_populates="contracts")


class OnsiteTask(UUIDPrimaryKey, Timestamps, Base):
    """On-site run-sheet item — 현장 운영."""

    __tablename__ = "site_onsite_tasks"

    program_id: Mapped[str] = mapped_column(ForeignKey("site_programs.id", ondelete="CASCADE"))
    day: Mapped[int] = mapped_column(default=1)
    at: Mapped[str | None] = mapped_column(String(8), nullable=True)  # "09:00"
    title: Mapped[str] = mapped_column(String(256))
    category: Mapped[str] = mapped_column(String(16), default="LOGISTICS")
    owner: Mapped[str | None] = mapped_column(String(64), nullable=True)
    status: Mapped[str] = mapped_column(String(8), default="TODO")  # TODO | DOING | DONE

    program: Mapped[Program] = relationship(back_populates="tasks")


class PostTripReport(UUIDPrimaryKey, Timestamps, Base):
    """Post-trip report — budget planned vs contracted vs actual + objectives."""

    __tablename__ = "site_posttrip_reports"

    program_id: Mapped[str] = mapped_column(
        ForeignKey("site_programs.id", ondelete="CASCADE"), unique=True
    )
    reference: Mapped[str] = mapped_column(String(24), unique=True, index=True)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    budget: Mapped[dict] = mapped_column(JSONColumn, default=dict)
    objectives_result: Mapped[dict] = mapped_column(JSONColumn, default=dict)
    nps: Mapped[Decimal | None] = mapped_column(Numeric(4, 1), nullable=True)
    status: Mapped[str] = mapped_column(String(8), default="DRAFT")  # DRAFT | FINAL

    program: Mapped[Program] = relationship(back_populates="report")
