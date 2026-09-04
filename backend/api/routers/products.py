from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, status

from backend.api.deps import pricing_service, registry_dep
from backend.pricing.service import PricingService
from backend.suppliers.registry import SupplierRegistry
from integrations.base.errors import SupplierError
from integrations.base.models import (
    AvailabilityRequest,
    AvailabilityResponse,
    Product,
    ProductType,
    SupplierSource,
)

router = APIRouter(prefix="/products", tags=["products"])


def _parse_id(product_id: str) -> tuple[SupplierSource, str]:
    if ":" not in product_id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "product id must be '<source>:<id>'")
    src, _ = product_id.split(":", 1)
    try:
        return SupplierSource(src), product_id
    except ValueError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"unknown source '{src}'") from exc


@router.get("/{product_id}", response_model=Product)
async def get_product(
    product_id: str, registry: SupplierRegistry = Depends(registry_dep)
) -> Product:
    source, pid = _parse_id(product_id)
    adapter = registry.get(source)
    if adapter is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"{source.value} not enabled")
    try:
        return await adapter.get_product(pid)
    except SupplierError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc


@router.get("/{product_id}/availability", response_model=AvailabilityResponse)
async def get_availability(
    product_id: str,
    start: date = Query(...),
    end: date | None = Query(None),
    travellers: int = Query(1, ge=1),
    registry: SupplierRegistry = Depends(registry_dep),
) -> AvailabilityResponse:
    source, pid = _parse_id(product_id)
    adapter = registry.get(source)
    if adapter is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"{source.value} not enabled")
    return await adapter.get_availability(
        pid, AvailabilityRequest(start_date=start, end_date=end, travellers=travellers)
    )


@router.get("/{product_id}/price")
async def get_price(
    product_id: str,
    product_type: ProductType = Query(ProductType.ACTIVITY),
    travel_date: date | None = Query(None),
    travellers: int = Query(1, ge=1),
    currency: str = Query("USD"),
    pricing: PricingService = Depends(pricing_service),
) -> dict:
    source, pid = _parse_id(product_id)
    quote = await pricing.quote(
        source=source,
        product_id=pid,
        product_type=product_type,
        travellers=travellers,
        travel_date=travel_date,
        currency=currency,
    )
    return {
        "product_id": quote.product_id,
        "source": quote.source.value,
        "currency": quote.currency,
        "supplier_total": str(quote.supplier_total),
        "price_changed": quote.price_changed,
        "price_token": quote.price_token,
        "quoted_at": quote.quoted_at,
        "commercial": quote.breakdown.as_dict(),
    }
