"""Vendor response shapes for the MyRealTrip Marketing Partner API.

TODO: VERIFY_EXTERNAL_API — assumptions only until partner docs are confirmed.
"""

from __future__ import annotations

from pydantic import BaseModel, Field


class MRTOffer(BaseModel):
    offerId: str
    title: str
    description: str | None = None
    region: str = "Seoul"
    category: str = "tour"  # tour | activity | stay | air
    price: int  # KRW, integer
    currency: str = "KRW"
    thumbnailUrl: str | None = None
    partnerCommissionRate: float = 0.0
    deepLink: str | None = None
    instantConfirm: bool = True


class MRTSearchResponse(BaseModel):
    items: list[MRTOffer] = Field(default_factory=list)
    total: int = 0


class MRTPrice(BaseModel):
    offerId: str
    price: int
    currency: str = "KRW"
    priceValidUntil: str | None = None
