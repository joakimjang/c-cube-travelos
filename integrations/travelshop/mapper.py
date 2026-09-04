"""TravelShop vendor models -> C-Cube canonical models."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

from integrations.base.models import (
    CancellationPolicy,
    InclusionGroup,
    ItineraryDay,
    Pickup,
    PricingResponse,
    Product,
    ProductType,
    ReviewSummary,
    RouteStop,
    ServiceType,
    SupplierSource,
)
from integrations.travelshop.models import TSPriceQuote, TSProduct

_TYPE_MAP = {
    "ACTIVITY": ProductType.ACTIVITY,
    "TOUR": ProductType.TOUR,
    "EXPERIENCE": ProductType.EXPERIENCE,
    "HOTEL": ProductType.HOTEL,
    "TRANSFER": ProductType.TRANSFER,
    "PACKAGE": ProductType.PACKAGE,
    "EVENT": ProductType.EVENT,
}
_INCLUDE_KINDS = {"guide", "meals", "transport", "entrance", "accommodation", "insurance", "other"}


def product_id(source_product_id: str) -> str:
    return f"travelshop:{source_product_id}"


def _cancellation(v: TSProduct) -> CancellationPolicy:
    if v.freeCancellationDays is not None:
        return CancellationPolicy(
            refundable=True,
            free_until_days_before=v.freeCancellationDays,
            description=f"Full refund up to {v.freeCancellationDays} day(s) before departure",
        )
    if v.freeCancellationHours:
        return CancellationPolicy(
            refundable=True,
            description=f"Free cancellation up to {v.freeCancellationHours}h before start",
        )
    return CancellationPolicy(refundable=False, description="Non-refundable")


def _pickup(raw: dict | None) -> Pickup | None:
    if not raw:
        return None
    return Pickup(location=str(raw.get("location", "")), time=raw.get("time"))


def _service_type(value: str) -> ServiceType | None:
    try:
        return ServiceType(value.upper())
    except ValueError:
        return None


def to_product(v: TSProduct) -> Product:
    return Product(
        id=product_id(v.productId),
        source=SupplierSource.TRAVELSHOP,
        source_product_id=v.productId,
        product_type=_TYPE_MAP.get(v.category.upper(), ProductType.ACTIVITY),
        title=v.name,
        description=v.summary,
        country=v.countryCode,
        city=v.cityName,
        destination=v.cityName or v.countryCode,
        duration=v.durationText,
        images=[img.url for img in v.images],
        inclusions=v.inclusions,
        exclusions=v.exclusions,
        inclusion_groups=[
            InclusionGroup.model_validate(
                {
                    "kind": g.kind if g.kind in _INCLUDE_KINDS else "other",
                    "items": g.items,
                    "attributes": g.attributes,
                }
            )
            for g in v.includeGroups
        ],
        cancellation_policy=_cancellation(v),
        route=[
            RouteStop.model_validate(
                {
                    "order": i + 1,
                    "name": s.name,
                    "geo_path": s.geoPath,
                    "role": s.role if s.role in ("start", "stop", "end") else "stop",
                }
            )
            for i, s in enumerate(v.route)
        ],
        pickup=_pickup(v.pickup),
        dropoff=_pickup(v.dropoff),
        itinerary=[
            ItineraryDay(day=d.day, title=d.title, blocks=[{**b} for b in d.blocks])
            for d in v.itinerary
        ],
        attributes={k: str(val) for k, val in v.attributes.items()},
        tags=v.tags,
        service_type=_service_type(v.serviceType),
        instant_confirmation=v.instantConfirmation,
        deposit_policy=v.depositText,
        reviews=ReviewSummary(rating=v.rating, count=v.reviewCount, sources=v.reviewSources)
        if v.rating is not None
        else None,
        supplier="TravelShop network",
        currency=v.currency,
        base_price=Decimal(str(v.netPrice)) if v.netPrice is not None else None,
        metadata={"vendor_category": v.category},
    )


def to_pricing_response(v: TSPriceQuote) -> PricingResponse:
    base = Decimal(str(v.netPrice))
    taxes = Decimal(str(v.taxes))
    return PricingResponse(
        product_id=product_id(v.productId),
        source=SupplierSource.TRAVELSHOP,
        currency=v.currency,
        base_price=base,
        taxes=taxes,
        total_price=base + taxes,
        quoted_at=datetime.now(UTC),
        price_token=v.priceToken,
    )
