from __future__ import annotations

from sqlalchemy import Boolean, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from database.models.base import Base, Timestamps, UUIDPrimaryKey
from database.models.types import JSONColumn as JSON_VARIANT


class Supplier(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "suppliers"

    source: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(128))
    enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    #: booking ownership / merchant-of-record / support responsibility (Section 33)
    commercial_terms: Mapped[dict] = mapped_column(JSON_VARIANT, default=dict)
    capabilities: Mapped[dict] = mapped_column(JSON_VARIANT, default=dict)


class SupplierIntegration(UUIDPrimaryKey, Timestamps, Base):
    """Section 20 — how to reach a supplier in a given environment.

    `credential_reference` is a *pointer* into a secret manager, never a secret.
    """

    __tablename__ = "supplier_integrations"
    __table_args__ = (UniqueConstraint("source", "environment"),)

    source: Mapped[str] = mapped_column(String(32), index=True)
    environment: Mapped[str] = mapped_column(String(16))  # sandbox | production
    base_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    auth_type: Mapped[str] = mapped_column(String(32), default="none")
    credential_reference: Mapped[str | None] = mapped_column(String(256), nullable=True)
    enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    priority: Mapped[int] = mapped_column(Integer, default=100)
    capabilities: Mapped[dict] = mapped_column(JSON_VARIANT, default=dict)
    rate_limit_per_minute: Mapped[int | None] = mapped_column(Integer, nullable=True)
    timeout_seconds: Mapped[int] = mapped_column(Integer, default=15)
