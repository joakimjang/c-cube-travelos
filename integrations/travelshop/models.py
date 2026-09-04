"""Vendor-side response shapes for TravelShop.

These reflect *assumptions* about the TravelShop Search/Content/Booking API and
are marked accordingly. Do not treat as verified.

TODO: VERIFY_EXTERNAL_API — replace with real schema once API docs are in hand.
"""

from __future__ import annotations

from pydantic import BaseModel, Field


class TSImage(BaseModel):
    url: str
    caption: str | None = None


class TSStop(BaseModel):
    name: str
    geoPath: list[str] = Field(default_factory=list)
    role: str = "stop"  # start | stop | end


class TSItineraryDay(BaseModel):
    day: int
    title: str | None = None
    blocks: list[dict] = Field(default_factory=list)  # [{"when": "Morning", "text": "..."}]


class TSIncludeGroup(BaseModel):
    kind: str  # guide | meals | transport | entrance | accommodation | insurance | other
    items: list[str] = Field(default_factory=list)
    attributes: dict = Field(default_factory=dict)


class TSProduct(BaseModel):
    productId: str
    name: str
    summary: str | None = None
    countryCode: str | None = None
    cityName: str | None = None
    durationText: str | None = None
    images: list[TSImage] = Field(default_factory=list)
    inclusions: list[str] = Field(default_factory=list)
    exclusions: list[str] = Field(default_factory=list)
    currency: str = "USD"
    netPrice: float | None = None
    category: str = "ACTIVITY"
    freeCancellationHours: int | None = None

    # --- structured detail (TODO: VERIFY_EXTERNAL_API — mirrors the detail page) ---
    freeCancellationDays: int | None = None
    depositText: str | None = None
    serviceType: str = "GROUP"  # GROUP | PRIVATE | EITHER
    instantConfirmation: bool = False
    tags: list[str] = Field(default_factory=list)
    attributes: dict = Field(default_factory=dict)
    route: list[TSStop] = Field(default_factory=list)
    pickup: dict | None = None  # {"location": "...", "time": "04:30"}
    dropoff: dict | None = None
    itinerary: list[TSItineraryDay] = Field(default_factory=list)
    includeGroups: list[TSIncludeGroup] = Field(default_factory=list)
    rating: float | None = None
    reviewCount: int = 0
    reviewSources: list[str] = Field(default_factory=list)


class TSSearchResult(BaseModel):
    results: list[TSProduct] = Field(default_factory=list)
    totalResults: int = 0


class TSPriceQuote(BaseModel):
    productId: str
    currency: str
    netPrice: float
    taxes: float = 0.0
    priceToken: str | None = None


class TSBookingAck(BaseModel):
    bookingReference: str
    status: str
    voucherUrl: str | None = None
