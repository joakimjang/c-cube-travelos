from __future__ import annotations

from integrations.base.errors import (
    SupplierAuthError,
    SupplierError,
    SupplierMalformedResponseError,
    SupplierSoldOutError,
    SupplierTimeoutError,
    SupplierUnavailableError,
)

_SUPPLIER = "travelshop"


def translate_http_error(status_code: int, body: dict | None) -> SupplierError:
    """Map a TravelShop HTTP error to the canonical taxonomy.

    TODO: VERIFY_EXTERNAL_API — refine once the real error-code list is known.
    """
    body = body or {}
    code = str(body.get("code") or body.get("error") or "")
    message = str(body.get("message") or body.get("detail") or f"HTTP {status_code}")

    if status_code in (401, 403):
        return SupplierAuthError(message, supplier=_SUPPLIER)
    if status_code == 409 or "sold_out" in code.lower():
        return SupplierSoldOutError(message, supplier=_SUPPLIER)
    if status_code == 422:
        return SupplierMalformedResponseError(message, supplier=_SUPPLIER)
    if status_code == 429 or status_code >= 500:
        return SupplierUnavailableError(message, supplier=_SUPPLIER)
    return SupplierError(message, supplier=_SUPPLIER)


def timeout_error(endpoint: str) -> SupplierTimeoutError:
    return SupplierTimeoutError(f"timeout calling {endpoint}", supplier=_SUPPLIER)
