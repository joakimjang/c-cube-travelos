"""The single interface every supplier integration implements (Section 5).

    C-Cube service  ->  SupplierAdapter  ->  vendor client  ->  external API

Rules enforced here:
  * `capabilities` is declared, not guessed. `BaseSupplierAdapter` raises
    `SupplierNotSupportedError` for any capability a subclass leaves unset,
    so services can rely on the contract.
  * Adapters return **canonical** models only (integrations.base.models).
  * Adapters raise **`SupplierError`** subclasses only.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from integrations.base.capabilities import SupplierCapabilities
from integrations.base.errors import SupplierNotSupportedError
from integrations.base.models import (
    AvailabilityRequest,
    AvailabilityResponse,
    BookingRequest,
    BookingResponse,
    CancellationRequest,
    CancellationResponse,
    PricingRequest,
    PricingResponse,
    Product,
    SearchRequest,
    SearchResponse,
    SupplierSource,
)


@runtime_checkable
class SupplierAdapter(Protocol):
    """Structural contract — see `BaseSupplierAdapter` for the concrete base."""

    source: SupplierSource
    capabilities: SupplierCapabilities

    async def search(self, request: SearchRequest) -> SearchResponse: ...

    async def get_product(self, product_id: str) -> Product: ...

    async def get_availability(
        self, product_id: str, request: AvailabilityRequest
    ) -> AvailabilityResponse: ...

    async def get_price(self, product_id: str, request: PricingRequest) -> PricingResponse: ...

    async def create_booking(self, request: BookingRequest) -> BookingResponse: ...

    async def get_booking(self, supplier_booking_id: str) -> BookingResponse: ...

    async def cancel_booking(self, request: CancellationRequest) -> CancellationResponse: ...


class BaseSupplierAdapter:
    """Concrete base: default every method to "capability not supported".

    A subclass overrides only what it can actually do and sets the matching
    flag on `capabilities`. Calling an un-implemented method fails fast and
    loud with `SupplierNotSupportedError` rather than returning something fake.
    """

    source: SupplierSource
    capabilities: SupplierCapabilities = SupplierCapabilities()

    def __init__(self) -> None:
        if not hasattr(self, "source"):
            raise TypeError(f"{type(self).__name__} must set a `source`")

    def _require(self, capability: str) -> None:
        if not self.capabilities.supports(capability):
            raise SupplierNotSupportedError(
                f"{self.source.value} adapter does not support `{capability}`",
                supplier=self.source.value,
            )

    async def search(self, request: SearchRequest) -> SearchResponse:
        self._require("search")
        raise NotImplementedError

    async def get_product(self, product_id: str) -> Product:
        self._require("content")
        raise NotImplementedError

    async def get_availability(
        self, product_id: str, request: AvailabilityRequest
    ) -> AvailabilityResponse:
        self._require("availability")
        raise NotImplementedError

    async def get_price(self, product_id: str, request: PricingRequest) -> PricingResponse:
        self._require("pricing")
        raise NotImplementedError

    async def create_booking(self, request: BookingRequest) -> BookingResponse:
        self._require("booking")
        raise NotImplementedError

    async def get_booking(self, supplier_booking_id: str) -> BookingResponse:
        self._require("booking")
        raise NotImplementedError

    async def cancel_booking(self, request: CancellationRequest) -> CancellationResponse:
        self._require("cancellation")
        raise NotImplementedError

    async def health_check(self) -> bool:
        """Cheap liveness probe used by the registry / observability."""
        return True
