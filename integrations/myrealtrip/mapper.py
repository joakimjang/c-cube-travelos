"""MyRealTrip vendor models -> C-Cube canonical models."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

from integrations.base.models import (
    CancellationPolicy,
    PricingBasis,
    PricingResponse,
    Product,
    ProductType,
    SupplierSource,
)
from integrations.myrealtrip.models import MRTOffer, MRTPrice

_TYPE_MAP = {
    "tour": ProductType.TOUR,
    "activity": ProductType.ACTIVITY,
    "stay": ProductType.HOTEL,
    "air": ProductType.FLIGHT,
    "experience": ProductType.EXPERIENCE,
}
# MyRealTrip embeds the pricing basis in the Korean title
_PER_VEHICLE_HINTS = ("차량당", "차량 당", "per vehicle", "차량가격")
_PER_GROUP_HINTS = ("단독", "그룹당", "팀당")


def product_id(offer_id: str) -> str:
    return f"myrealtrip:{offer_id}"


def _pricing_basis(title: str) -> PricingBasis:
    t = title.lower()
    if any(h in title for h in _PER_VEHICLE_HINTS) or "per vehicle" in t:
        return PricingBasis.PER_VEHICLE
    if any(h in title for h in _PER_GROUP_HINTS):
        return PricingBasis.PER_GROUP
    return PricingBasis.PER_PERSON


def to_product(v: MRTOffer) -> Product:
    return Product(
        id=product_id(v.offerId),
        source=SupplierSource.MYREALTRIP,
        source_product_id=v.offerId,
        product_type=_TYPE_MAP.get(v.category.lower(), ProductType.ACTIVITY),
        title=v.title,
        description=v.description,
        country="KR",
        city=v.region,
        destination=v.region,
        images=[v.thumbnailUrl] if v.thumbnailUrl else [],
        cancellation_policy=CancellationPolicy(
            refundable=True,
            description="무료취소 — 상품별 정책 상이 (TODO: VERIFY_EXTERNAL_API)",
        ),
        pricing_basis=_pricing_basis(v.title),
        instant_confirmation=v.instantConfirm,
        supplier="MyRealTrip",
        currency=v.currency,
        base_price=Decimal(v.price),
        commission=Decimal(str(round(v.price * v.partnerCommissionRate, 2))),
        booking_requirements=(
            [] if v.instantConfirm else ["Request confirmation (not instant)"]
        ),
        metadata={
            "deep_link": v.deepLink,
            "instant_confirm": v.instantConfirm,
            "partner_commission_rate": v.partnerCommissionRate,
        },
    )


def to_pricing_response(v: MRTPrice) -> PricingResponse:
    total = Decimal(v.price)
    return PricingResponse(
        product_id=product_id(v.offerId),
        source=SupplierSource.MYREALTRIP,
        currency=v.currency,
        base_price=total,
        taxes=Decimal("0"),
        total_price=total,
        quoted_at=datetime.now(UTC),
        price_token=v.priceValidUntil,
    )
