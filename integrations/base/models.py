"""C-Cube canonical travel schemas.

Every external product / offer / booking is mapped into these models by an
adapter's `mapper.py`. Code above the adapter layer only ever touches canonical
models — it must not know TravelShop's or ShareValue's field names.

Money is represented as `Decimal` amount + ISO-4217 `currency`. Never float.
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field


# --------------------------------------------------------------------------- #
# Enums
# --------------------------------------------------------------------------- #
class SupplierSource(str, Enum):
    TRAVELSHOP = "travelshop"
    MYREALTRIP = "myrealtrip"
    SHAREVALUE = "sharevalue"
    CCUBE_INTERNAL = "ccube_internal"


class ProductType(str, Enum):
    TOUR = "TOUR"
    ACTIVITY = "ACTIVITY"
    EXPERIENCE = "EXPERIENCE"
    HOTEL = "HOTEL"
    TRANSFER = "TRANSFER"
    FLIGHT = "FLIGHT"
    PACKAGE = "PACKAGE"
    DMC_SERVICE = "DMC_SERVICE"
    EVENT = "EVENT"


class CabinClass(str, Enum):
    ECONOMY = "ECONOMY"
    PREMIUM_ECONOMY = "PREMIUM_ECONOMY"
    BUSINESS = "BUSINESS"
    FIRST = "FIRST"


class TripType(str, Enum):
    ONE_WAY = "ONE_WAY"
    ROUND_TRIP = "ROUND_TRIP"
    MULTI_CITY = "MULTI_CITY"


class ServiceType(str, Enum):
    """Group vs private is a booking-time choice on many tours (TravelShop)."""

    GROUP = "GROUP"
    PRIVATE = "PRIVATE"
    EITHER = "EITHER"


class PricingBasis(str, Enum):
    """MyRealTrip prices some products per-vehicle / per-group, not per-person."""

    PER_PERSON = "PER_PERSON"
    PER_VEHICLE = "PER_VEHICLE"
    PER_GROUP = "PER_GROUP"


class LegalClassification(str, Enum):
    """Which regulatory regime this product/service falls under in Korea.

    shortcut: values reflect our working legal analysis only, not counsel's
    sign-off; a product stays UNDETERMINED until a licensed Korean lawyer or
    administrative agent confirms it (관광진흥법 여행업 등록 여부 등).
    """

    TRAVEL_AGENCY_SERVICE = "TRAVEL_AGENCY_SERVICE"
    PROFESSIONAL_SERVICE = "PROFESSIONAL_SERVICE"
    SUPPLIER_SERVICE = "SUPPLIER_SERVICE"
    UNDETERMINED = "UNDETERMINED"


class BookingMode(str, Enum):
    DIRECT = "DIRECT"
    SUPPLIER_BOOKING = "SUPPLIER_BOOKING"
    API_BOOKING = "API_BOOKING"
    MANUAL = "MANUAL"


class MerchantOfRecord(str, Enum):
    C_CUBE = "C_CUBE"
    SUPPLIER = "SUPPLIER"
    PARTNER = "PARTNER"
    CLIENT = "CLIENT"


class ContractModel(str, Enum):
    TRAVEL_CONTRACT = "TRAVEL_CONTRACT"
    SERVICE_CONTRACT = "SERVICE_CONTRACT"
    AGENCY_CONTRACT = "AGENCY_CONTRACT"
    SUBCONTRACT = "SUBCONTRACT"


# --------------------------------------------------------------------------- #
# Money
# --------------------------------------------------------------------------- #
class Money(BaseModel):
    amount: Decimal
    currency: str = Field(min_length=3, max_length=3)

    def __str__(self) -> str:  # pragma: no cover
        return f"{self.amount} {self.currency}"


# --------------------------------------------------------------------------- #
# Canonical Product (Section 4)  — structured shape informed by supplier sites
# (see docs/supplier-analysis/synthesis.md §A1)
# --------------------------------------------------------------------------- #
class CancellationPolicy(BaseModel):
    """Machine-readable where possible (TravelShop = 'free up to N days before')."""

    refundable: bool = False
    free_cancellation_until: datetime | None = None
    #: TravelShop's uniform rule — full refund up to N days before departure
    free_until_days_before: int | None = None
    #: optional stepped policy: [{"days_before": 7, "refund_pct": 50}, ...]
    tiers: list[dict[str, Any]] = Field(default_factory=list)
    description: str | None = None
    raw: dict[str, Any] = Field(default_factory=dict)


class InclusionGroup(BaseModel):
    """Structured 'what's included' — TravelShop groups by guide/meals/transport."""

    kind: Literal[
        "guide", "meals", "transport", "entrance", "accommodation", "insurance", "other"
    ]
    items: list[str] = Field(default_factory=list)
    attributes: dict[str, Any] = Field(
        default_factory=dict, description='e.g. {"language": "English", "dietary": ["halal"]}'
    )


class RouteStop(BaseModel):
    order: int
    name: str
    geo_path: list[str] = Field(default_factory=list, description='["Europe","Turkey","Nevsehir"]')
    role: Literal["start", "stop", "end"] = "stop"
    #: links to a C-Cube PointOfInterest for the docent layer (backend/content)
    poi_ref: str | None = None


class Pickup(BaseModel):
    location: str
    time: str | None = Field(default=None, description='local clock time, e.g. "04:30"')


class ItineraryDay(BaseModel):
    day: int
    title: str | None = None
    #: time-of-day blocks: [{"when": "Morning", "text": "..."}]
    blocks: list[dict[str, str]] = Field(default_factory=list)


class ReviewSummary(BaseModel):
    rating: float
    count: int = 0
    sources: list[str] = Field(default_factory=list, description='["Google", "TripAdvisor"]')


class AvailabilityWindow(BaseModel):
    """Slot model — fits day activities (a date with time slots / seats)."""

    date: date
    slots: int | None = None
    times: list[str] = Field(default_factory=list)
    price: Money | None = None


class Departure(BaseModel):
    """Departure model — fits multiday tours (a fixed start→end with its own price)."""

    departure_id: str
    start_date: date
    end_date: date
    service_type: ServiceType = ServiceType.GROUP
    price: Money | None = None
    seats_left: int | None = None
    booking_deadline: datetime | None = None


class Product(BaseModel):
    """The C-Cube canonical product. Adapters produce these; nothing else does."""

    id: str = Field(description="C-Cube product id — stable, source-prefixed")
    source: SupplierSource
    source_product_id: str
    product_type: ProductType

    title: str
    description: str | None = None
    destination: str | None = None
    country: str | None = None
    city: str | None = None
    duration: str | None = Field(default=None, description="ISO-8601 duration or human text")

    images: list[str] = Field(default_factory=list)
    #: flat lists kept for simple products; `inclusion_groups` is the rich form
    inclusions: list[str] = Field(default_factory=list)
    exclusions: list[str] = Field(default_factory=list)
    inclusion_groups: list[InclusionGroup] = Field(default_factory=list)
    cancellation_policy: CancellationPolicy | None = None

    # --- structure from the supplier analysis (docs/supplier-analysis) ------ #
    route: list[RouteStop] = Field(default_factory=list)
    pickup: Pickup | None = None
    dropoff: Pickup | None = None
    itinerary: list[ItineraryDay] = Field(default_factory=list)
    attributes: dict[str, str] = Field(
        default_factory=dict,
        description="max_group_size, physical_level, guiding_method, age_requirement, operated_in …",
    )
    tags: list[str] = Field(default_factory=list)
    service_type: ServiceType | None = None
    pricing_basis: PricingBasis = PricingBasis.PER_PERSON
    instant_confirmation: bool = False
    reviews: ReviewSummary | None = None
    deposit_policy: str | None = Field(
        default=None, description='e.g. "25% prepayment until 30 days before departure"'
    )

    supplier: str | None = Field(default=None, description="operating supplier name behind the source")
    currency: str = "USD"
    base_price: Decimal | None = Field(default=None, description="supplier net / cost price")
    selling_price: Decimal | None = Field(default=None, description="indicative C-Cube price")
    commission: Decimal | None = None

    availability: list[AvailabilityWindow] = Field(default_factory=list)
    departures: list[Departure] = Field(default_factory=list)
    booking_requirements: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)

    # --- commercial & legal classification layer -------------------------- #
    legal_classification: LegalClassification = LegalClassification.UNDETERMINED
    booking_mode: BookingMode | None = None
    merchant_of_record: MerchantOfRecord | None = None
    contract_model: ContractModel | None = None


# --------------------------------------------------------------------------- #
# Search
# --------------------------------------------------------------------------- #
class SearchRequest(BaseModel):
    """Normalized C-Cube search request (Section 8)."""

    query: str | None = None
    destination: str | None = None
    country: str | None = None
    city: str | None = None
    product_types: list[ProductType] = Field(default_factory=list)
    start_date: date | None = None
    end_date: date | None = None
    travellers: int = 1
    interests: list[str] = Field(default_factory=list)
    budget_max: Decimal | None = None
    currency: str = "USD"
    locale: str = "en"
    limit: int = 50
    correlation_id: str | None = None


class SearchResponse(BaseModel):
    products: list[Product] = Field(default_factory=list)
    source: SupplierSource | None = None
    total: int = 0
    partial: bool = Field(default=False, description="True when a supplier failed and was skipped")
    diagnostics: dict[str, Any] = Field(default_factory=dict)


# --------------------------------------------------------------------------- #
# Availability
# --------------------------------------------------------------------------- #
class AvailabilityRequest(BaseModel):
    start_date: date
    end_date: date | None = None
    travellers: int = 1
    options: dict[str, Any] = Field(default_factory=dict)


class AvailabilityResponse(BaseModel):
    product_id: str
    source: SupplierSource
    available: bool
    #: slot model (day activities) and/or departure model (multiday tours)
    windows: list[AvailabilityWindow] = Field(default_factory=list)
    departures: list[Departure] = Field(default_factory=list)
    checked_at: datetime
    raw: dict[str, Any] = Field(default_factory=dict)


# --------------------------------------------------------------------------- #
# Pricing
# --------------------------------------------------------------------------- #
class PricingRequest(BaseModel):
    travel_date: date | None = None
    travellers: int = 1
    options: dict[str, Any] = Field(default_factory=dict)
    #: echoed back from a prior quote so the adapter can detect a change
    previous_amount: Decimal | None = None
    currency: str = "USD"


class PricingResponse(BaseModel):
    product_id: str
    source: SupplierSource
    currency: str
    base_price: Decimal = Field(description="supplier net / cost")
    taxes: Decimal = Decimal("0")
    total_price: Decimal = Field(description="supplier gross, before C-Cube commercial layer")
    price_changed: bool = False
    quoted_at: datetime
    #: opaque token the supplier expects back at booking time
    price_token: str | None = None
    ticketing_deadline: datetime | None = None
    raw: dict[str, Any] = Field(default_factory=dict)


# --------------------------------------------------------------------------- #
# Booking / Cancellation
# --------------------------------------------------------------------------- #
class Passenger(BaseModel):
    first_name: str
    last_name: str
    date_of_birth: date | None = None
    nationality: str | None = None
    passport_number: str | None = None
    email: str | None = None
    phone: str | None = None
    is_lead: bool = False


class BookingRequest(BaseModel):
    product_id: str
    source: SupplierSource
    travel_date: date | None = None
    passengers: list[Passenger] = Field(default_factory=list)
    price_token: str | None = None
    expected_amount: Decimal | None = None
    currency: str = "USD"
    #: REQUIRED — same key ⇒ same supplier booking, never a duplicate (Section 18)
    idempotency_key: str
    contact_email: str | None = None
    notes: str | None = None
    options: dict[str, Any] = Field(default_factory=dict)


class BookingResponse(BaseModel):
    source: SupplierSource
    supplier_booking_id: str | None = None
    status: str = Field(description="supplier-native status string, mapped upstream")
    confirmed: bool = False
    documents: list[str] = Field(default_factory=list, description="voucher / e-ticket URLs")
    total_price: Money | None = None
    ticketing_deadline: datetime | None = None
    supplier_fare_timestamp: datetime | None = None
    raw: dict[str, Any] = Field(default_factory=dict)


class CancellationRequest(BaseModel):
    supplier_booking_id: str
    source: SupplierSource
    reason: str | None = None
    idempotency_key: str


class CancellationResponse(BaseModel):
    source: SupplierSource
    supplier_booking_id: str
    cancelled: bool
    refund_amount: Money | None = None
    refund_status: str | None = None
    raw: dict[str, Any] = Field(default_factory=dict)


# --------------------------------------------------------------------------- #
# Flight domain (Section 7) — a first-class abstraction, not a generic product
# --------------------------------------------------------------------------- #
class FlightSearchRequest(BaseModel):
    origin: str = Field(min_length=3, max_length=3, description="IATA")
    destination: str = Field(min_length=3, max_length=3, description="IATA")
    departure_date: date
    return_date: date | None = None
    adults: int = 1
    children: int = 0
    infants: int = 0
    cabin: CabinClass = CabinClass.ECONOMY
    trip_type: TripType = TripType.ROUND_TRIP
    currency: str = "USD"
    correlation_id: str | None = None


class FlightSegment(BaseModel):
    carrier: str
    flight_number: str
    origin: str
    destination: str
    departure_time: datetime
    arrival_time: datetime
    cabin: CabinClass
    aircraft: str | None = None
    duration_minutes: int | None = None


class BaggageAllowance(BaseModel):
    checked_pieces: int | None = None
    checked_weight_kg: int | None = None
    cabin_kg: int | None = None


class SupplierCapabilitiesRef(BaseModel):
    """Lightweight per-offer capability hints (can differ from adapter defaults)."""

    can_book: bool = False
    can_ticket: bool = False
    can_void: bool = False
    can_refund: bool = False
    deep_link_only: bool = False


class FlightOffer(BaseModel):
    source: SupplierSource
    offer_id: str
    validating_carrier: str
    segments: list[FlightSegment]
    baggage: BaggageAllowance | None = None
    fare_family: str | None = None
    rules: dict[str, Any] = Field(default_factory=dict)
    currency: str
    total_price: Decimal
    ticketing_deadline: datetime | None = None
    #: capture time of the supplier fare — required safeguard (Section 7)
    fare_timestamp: datetime
    booking_capabilities: SupplierCapabilitiesRef | None = None
    raw: dict[str, Any] = Field(default_factory=dict)
