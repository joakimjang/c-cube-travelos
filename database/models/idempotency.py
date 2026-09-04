from __future__ import annotations

from sqlalchemy import String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from database.models.base import Base, Timestamps, UUIDPrimaryKey
from database.models.types import JSONColumn


class IdempotencyKey(UUIDPrimaryKey, Timestamps, Base):
    """Booking/payment idempotency (Section 18).

    First request for a `(scope, key)` inserts a row and does the work; a
    replay finds the row and returns the stored response instead of calling the
    supplier twice.
    """

    __tablename__ = "idempotency_keys"
    __table_args__ = (UniqueConstraint("scope", "key"),)

    scope: Mapped[str] = mapped_column(String(32), index=True)  # e.g. "booking.create"
    key: Mapped[str] = mapped_column(String(128), index=True)
    request_fingerprint: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(16), default="in_progress")  # in_progress|done|failed
    response: Mapped[dict | None] = mapped_column(JSONColumn, nullable=True)
