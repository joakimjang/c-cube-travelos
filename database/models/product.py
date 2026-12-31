from __future__ import annotations

from decimal import Decimal

from sqlalchemy import Index, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from database.models.base import Base, Timestamps, UUIDPrimaryKey
from database.models.types import JSONColumn


class ProductRecord(UUIDPrimaryKey, Timestamps, Base):
    """Synchronized operational copy of a supplier product (Section 25).

    Not the source of truth for price/availability — those are revalidated
    live before booking. This exists for search caching, journey building and
    audit.
    """

    __tablename__ = "products"
    __table_args__ = (
        UniqueConstraint("source", "source_product_id"),
        Index("ix_products_type_country", "product_type", "country"),
    )

    source: Mapped[str] = mapped_column(String(32), index=True)
    source_product_id: Mapped[str] = mapped_column(String(128))
    product_type: Mapped[str] = mapped_column(String(24), index=True)

    title: Mapped[str] = mapped_column(String(512))
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    country: Mapped[str | None] = mapped_column(String(64), nullable=True)
    city: Mapped[str | None] = mapped_column(String(128), nullable=True)
    destination: Mapped[str | None] = mapped_column(String(256), nullable=True)

    currency: Mapped[str] = mapped_column(String(3), default="USD")
    base_price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    selling_price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)

    # commercial & legal classification layer — see integrations.base.models
    legal_classification: Mapped[str] = mapped_column(String(32), default="UNDETERMINED")
    booking_mode: Mapped[str | None] = mapped_column(String(32), nullable=True)
    merchant_of_record: Mapped[str | None] = mapped_column(String(32), nullable=True)
    contract_model: Mapped[str | None] = mapped_column(String(32), nullable=True)

    payload: Mapped[dict] = mapped_column(JSONColumn, default=dict, doc="full canonical Product json")
