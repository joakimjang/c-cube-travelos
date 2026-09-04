from __future__ import annotations

from integrations.base.errors import (
    SupplierAuthError,
    SupplierBookingError,
    SupplierError,
    SupplierPriceChangedError,
    SupplierSoldOutError,
    SupplierTimeoutError,
    SupplierUnavailableError,
)

_SUPPLIER = "sharevalue"


def translate_http_error(status_code: int, body: dict | None) -> SupplierError:
    """TODO: VERIFY_EXTERNAL_API — map to real GDS/ShareValue error codes."""
    body = body or {}
    code = str(body.get("errorCode") or "")
    message = str(body.get("message") or f"HTTP {status_code}")

    if status_code in (401, 403):
        return SupplierAuthError(message, supplier=_SUPPLIER)
    if "PRICE" in code.upper() or status_code == 409:
        return SupplierPriceChangedError(message, supplier=_SUPPLIER)
    if "SOLD" in code.upper() or "AVAIL" in code.upper():
        return SupplierSoldOutError(message, supplier=_SUPPLIER)
    if "TICKET" in code.upper() or "PNR" in code.upper():
        return SupplierBookingError(message, supplier=_SUPPLIER)
    if status_code == 429 or status_code >= 500:
        return SupplierUnavailableError(message, supplier=_SUPPLIER)
    return SupplierError(message, supplier=_SUPPLIER)


def timeout_error(endpoint: str) -> SupplierTimeoutError:
    return SupplierTimeoutError(f"timeout calling {endpoint}", supplier=_SUPPLIER)
