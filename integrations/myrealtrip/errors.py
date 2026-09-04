from __future__ import annotations

from integrations.base.errors import (
    SupplierAuthError,
    SupplierError,
    SupplierSoldOutError,
    SupplierTimeoutError,
    SupplierUnavailableError,
)

_SUPPLIER = "myrealtrip"


def translate_http_error(status_code: int, body: dict | None) -> SupplierError:
    """TODO: VERIFY_EXTERNAL_API — align with the real Partner API error codes."""
    body = body or {}
    message = str(body.get("message") or body.get("errorMessage") or f"HTTP {status_code}")
    if status_code in (401, 403):
        return SupplierAuthError(message, supplier=_SUPPLIER)
    if status_code == 404:
        return SupplierSoldOutError(message, supplier=_SUPPLIER)
    if status_code == 429 or status_code >= 500:
        return SupplierUnavailableError(message, supplier=_SUPPLIER)
    return SupplierError(message, supplier=_SUPPLIER)


def timeout_error(endpoint: str) -> SupplierTimeoutError:
    return SupplierTimeoutError(f"timeout calling {endpoint}", supplier=_SUPPLIER)
