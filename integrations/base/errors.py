"""Supplier error taxonomy.

Adapters MUST translate every external failure into one of these. Services
above the adapter layer only ever catch `SupplierError` (or a subclass) — they
never see `httpx` / vendor exceptions. This is what keeps a single supplier
outage from crashing the platform (Section 24).
"""

from __future__ import annotations


class SupplierError(Exception):
    """Base class for every adapter-surfaced failure."""

    #: coarse machine code, surfaced in logs and API error envelopes
    code: str = "supplier_error"
    #: whether a retry / fallback to another supplier could plausibly succeed
    retryable: bool = False

    def __init__(self, message: str, *, supplier: str | None = None, code: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.supplier = supplier
        if code:
            self.code = code

    def __str__(self) -> str:  # pragma: no cover - trivial
        prefix = f"[{self.supplier}] " if self.supplier else ""
        return f"{prefix}{self.message}"


class SupplierAuthError(SupplierError):
    code = "supplier_auth"
    retryable = False


class SupplierTimeoutError(SupplierError):
    code = "supplier_timeout"
    retryable = True


class SupplierUnavailableError(SupplierError):
    """Supplier reachable but returned 5xx / maintenance / circuit open."""

    code = "supplier_unavailable"
    retryable = True


class SupplierNotSupportedError(SupplierError):
    """The adapter does not implement this capability (see SupplierCapabilities)."""

    code = "supplier_capability_missing"
    retryable = False


class SupplierPriceChangedError(SupplierError):
    """Revalidation returned a different price than the quote the customer saw."""

    code = "supplier_price_changed"
    retryable = False

    def __init__(
        self,
        message: str,
        *,
        supplier: str | None = None,
        old_amount: float | None = None,
        new_amount: float | None = None,
        currency: str | None = None,
    ) -> None:
        super().__init__(message, supplier=supplier)
        self.old_amount = old_amount
        self.new_amount = new_amount
        self.currency = currency


class SupplierSoldOutError(SupplierError):
    code = "supplier_sold_out"
    retryable = False


class SupplierBookingError(SupplierError):
    """Booking/ticketing failed on the supplier side after it was attempted."""

    code = "supplier_booking_failed"
    retryable = False


class SupplierMalformedResponseError(SupplierError):
    """Response did not match the vendor schema the mapper expects."""

    code = "supplier_malformed_response"
    retryable = False
