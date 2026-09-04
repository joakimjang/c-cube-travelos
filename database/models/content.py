"""Persisted docent / 길라잡이 content (backend.content).

C-Cube-owned (spec §25). JSON columns hold the rich structure; a few columns
are promoted for querying (city, topic, locale, poi_ref).
"""

from __future__ import annotations

from sqlalchemy import Float, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from database.models.base import Base, Timestamps, UUIDPrimaryKey
from database.models.types import JSONColumn


class PointOfInterestRecord(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "points_of_interest"

    ref: Mapped[str] = mapped_column(String(128), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(256))
    city: Mapped[str] = mapped_column(String(128), index=True)
    country: Mapped[str | None] = mapped_column(String(64), nullable=True)
    category: Mapped[str] = mapped_column(String(24), default="OTHER")
    lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    lon: Mapped[float | None] = mapped_column(Float, nullable=True)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    payload: Mapped[dict] = mapped_column(JSONColumn, default=dict, doc="full PointOfInterest json")


class DocentNoteRecord(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "docent_notes"
    __table_args__ = (UniqueConstraint("poi_ref", "locale"),)

    poi_ref: Mapped[str] = mapped_column(String(128), index=True)
    locale: Mapped[str] = mapped_column(String(8), default="en")
    headline: Mapped[str] = mapped_column(String(512))
    audio_url: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    is_scaffold: Mapped[bool] = mapped_column(default=True)
    payload: Mapped[dict] = mapped_column(JSONColumn, default=dict, doc="full DocentNote json")


class LocalGuideRecord(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "local_guides"
    __table_args__ = (UniqueConstraint("city", "topic", "locale"),)

    city: Mapped[str] = mapped_column(String(128), index=True)
    topic: Mapped[str] = mapped_column(String(24), index=True)
    locale: Mapped[str] = mapped_column(String(8), default="en")
    is_scaffold: Mapped[bool] = mapped_column(default=True)
    payload: Mapped[dict] = mapped_column(JSONColumn, default=dict, doc="full LocalGuide json")
