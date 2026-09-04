"""Uniform error envelope. Supplier failures never surface as 500 (Section 24)."""

from __future__ import annotations

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

from backend.booking.service import IdempotencyConflict
from backend.booking.state_machine import InvalidTransition
from backend.core.correlation import get_correlation_id
from integrations.base.errors import (
    SupplierError,
    SupplierPriceChangedError,
    SupplierSoldOutError,
    SupplierTimeoutError,
    SupplierUnavailableError,
)


def _envelope(code: str, message: str, http: int, extra: dict | None = None) -> JSONResponse:
    body = {
        "error": {"code": code, "message": message, "correlation_id": get_correlation_id()},
    }
    if extra:
        body["error"].update(extra)
    return JSONResponse(status_code=http, content=body)


def install_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(SupplierPriceChangedError)
    async def _price_changed(_: Request, exc: SupplierPriceChangedError) -> JSONResponse:
        return _envelope(
            exc.code,
            str(exc),
            status.HTTP_409_CONFLICT,
            {"old_amount": exc.old_amount, "new_amount": exc.new_amount, "currency": exc.currency},
        )

    @app.exception_handler(SupplierSoldOutError)
    async def _sold_out(_: Request, exc: SupplierSoldOutError) -> JSONResponse:
        return _envelope(exc.code, str(exc), status.HTTP_409_CONFLICT)

    @app.exception_handler(SupplierTimeoutError)
    @app.exception_handler(SupplierUnavailableError)
    async def _upstream(_: Request, exc: SupplierError) -> JSONResponse:
        return _envelope(exc.code, str(exc), status.HTTP_502_BAD_GATEWAY)

    @app.exception_handler(SupplierError)
    async def _supplier(_: Request, exc: SupplierError) -> JSONResponse:
        return _envelope(exc.code, str(exc), status.HTTP_422_UNPROCESSABLE_ENTITY)

    @app.exception_handler(InvalidTransition)
    async def _transition(_: Request, exc: InvalidTransition) -> JSONResponse:
        return _envelope("invalid_state_transition", str(exc), status.HTTP_409_CONFLICT)

    @app.exception_handler(IdempotencyConflict)
    async def _idem(_: Request, exc: IdempotencyConflict) -> JSONResponse:
        return _envelope(
            "idempotency_conflict",
            "idempotency key reused with a different request body",
            status.HTTP_409_CONFLICT,
        )
