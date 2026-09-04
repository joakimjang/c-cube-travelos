from __future__ import annotations

import time

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from backend.core.correlation import get_correlation_id, new_correlation_id, set_correlation_id
from backend.core.logging import get_logger

log = get_logger("http")
_HEADER = "X-Correlation-ID"


class CorrelationIdMiddleware(BaseHTTPMiddleware):
    """Assigns/propagates a correlation id and logs one line per request (Section 19)."""

    async def dispatch(self, request: Request, call_next):
        incoming = request.headers.get(_HEADER)
        cid = set_correlation_id(incoming or new_correlation_id())
        request.state.correlation_id = cid

        started = time.perf_counter()
        try:
            response: Response = await call_next(request)
        except Exception:
            log.exception(
                "request_unhandled_error",
                method=request.method,
                path=request.url.path,
            )
            raise
        latency = (time.perf_counter() - started) * 1000
        response.headers[_HEADER] = get_correlation_id()
        log.info(
            "request",
            method=request.method,
            path=request.url.path,
            status=response.status_code,
            latency_ms=round(latency, 1),
        )
        return response
