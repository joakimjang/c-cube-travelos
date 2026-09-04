"""PricingService — the C-Cube view of price.

Responsibilities:
  * ask the owning supplier adapter for a *fresh* supplier price
  * detect a price change vs. what the customer last saw (safeguard, Section 7)
  * apply the commercial layer to produce the customer-facing number

The AI engine must never invent a price — it calls this (Section 12).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from backend.core.logging import get_logger
from backend.pricing.commercial import (
    CommercialBreakdown,
    CommercialRuleEngine,
    PricingContext,
    default_commercial_engine,
)
from backend.suppliers.registry import SupplierRegistry
from integrations.base.errors import SupplierError, SupplierPriceChangedError
from integrations.base.models import PricingRequest, ProductType, SupplierSource

log = get_logger("pricing")


@dataclass
class QuotedPrice:
    source: SupplierSource
    product_id: str
    currency: str
    supplier_total: Decimal
    breakdown: CommercialBreakdown
    price_changed: bool
    price_token: str | None
    quoted_at: str
    ticketing_deadline: str | None


class PricingService:
    def __init__(
        self,
        registry: SupplierRegistry,
        commercial: CommercialRuleEngine | None = None,
    ) -> None:
        self._registry = registry
        self._commercial = commercial or default_commercial_engine

    async def quote(
        self,
        *,
        source: SupplierSource,
        product_id: str,
        product_type: ProductType,
        travellers: int = 1,
        travel_date: date | None = None,
        currency: str = "USD",
        previous_amount: Decimal | None = None,
        channel: str = "companion",
        customer_type: str = "b2c",
        promotion_code: str | None = None,
        corporate_client_id: str | None = None,
        raise_on_change: bool = False,
    ) -> QuotedPrice:
        adapter = self._registry.require(source)
        if not adapter.capabilities.supports("pricing"):
            raise SupplierError(
                f"{source.value} cannot price", supplier=source.value, code="supplier_capability_missing"
            )

        resp = await adapter.get_price(
            product_id,
            PricingRequest(
                travel_date=travel_date,
                travellers=travellers,
                previous_amount=previous_amount,
                currency=currency,
            ),
        )

        changed = resp.price_changed or (
            previous_amount is not None and Decimal(previous_amount) != resp.total_price
        )
        if changed and raise_on_change:
            raise SupplierPriceChangedError(
                "supplier price changed since last quote",
                supplier=source.value,
                old_amount=float(previous_amount) if previous_amount is not None else None,
                new_amount=float(resp.total_price),
                currency=resp.currency,
            )

        ctx = PricingContext(
            source=source,
            product_type=product_type,
            channel=channel,
            customer_type=customer_type,
            corporate_client_id=corporate_client_id,
            promotion_code=promotion_code,
            travel_date=travel_date,
        )
        breakdown = self._commercial.compute(
            supplier_price=resp.total_price,
            currency=resp.currency,
            ctx=ctx,
            tax=resp.taxes,
        )
        log.info(
            "price_quoted",
            supplier=source.value,
            product_id=product_id,
            supplier_total=str(resp.total_price),
            customer_price=str(breakdown.customer_price),
            price_changed=changed,
        )
        return QuotedPrice(
            source=source,
            product_id=product_id,
            currency=resp.currency,
            supplier_total=resp.total_price,
            breakdown=breakdown,
            price_changed=changed,
            price_token=resp.price_token,
            quoted_at=resp.quoted_at.isoformat(),
            ticketing_deadline=resp.ticketing_deadline.isoformat() if resp.ticketing_deadline else None,
        )
