"""Structured logging + a redaction filter.

`DO NOT log: API secrets, passwords, full payment card data, unnecessary
passport information` (Section 19). `bind_supplier_call` produces exactly the
fields Section 19 requires and nothing sensitive.
"""

from __future__ import annotations

import logging
import re
import sys
from collections.abc import MutableMapping
from typing import Any

import structlog

from backend.core.config import settings
from backend.core.correlation import get_correlation_id

_SECRET_KEYS = re.compile(
    r"(api[_-]?key|secret|password|passwd|token|authorization|pcc|card[_-]?number|cvv|passport)",
    re.IGNORECASE,
)
_REDACTED = "***redacted***"


def _redact(_: Any, __: str, event_dict: MutableMapping[str, Any]) -> MutableMapping[str, Any]:
    for key in list(event_dict.keys()):
        if _SECRET_KEYS.search(key):
            event_dict[key] = _REDACTED
    return event_dict


def _add_correlation_id(
    _: Any, __: str, event_dict: MutableMapping[str, Any]
) -> MutableMapping[str, Any]:
    event_dict.setdefault("correlation_id", get_correlation_id())
    return event_dict


def configure_logging() -> None:
    level = getattr(logging, settings.log_level.upper(), logging.INFO)
    logging.basicConfig(format="%(message)s", stream=sys.stdout, level=level)

    renderer = (
        structlog.dev.ConsoleRenderer()
        if settings.debug
        else structlog.processors.JSONRenderer()
    )
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            _add_correlation_id,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),
            _redact,
            structlog.processors.StackInfoRenderer(),
            renderer,
        ],
        wrapper_class=structlog.make_filtering_bound_logger(level),
        cache_logger_on_first_use=True,
    )


def get_logger(name: str | None = None) -> Any:
    return structlog.get_logger(name)


def bind_supplier_call(
    *,
    supplier: str,
    endpoint: str,
    status: str,
    latency_ms: float,
    error_code: str | None = None,
) -> None:
    """Emit the canonical supplier-call log line (Section 19) + feed telemetry."""
    get_logger("supplier_call").info(
        "supplier_call",
        supplier=supplier,
        endpoint=endpoint,
        status=status,
        latency_ms=round(latency_ms, 1),
        error_code=error_code,
    )
    # keep the last N in memory for the admin dashboard (import here to avoid a cycle)
    from backend.core.telemetry import record_supplier_call

    record_supplier_call(
        correlation_id=get_correlation_id(),
        supplier=supplier,
        endpoint=endpoint,
        status=status,
        latency_ms=latency_ms,
        error_code=error_code,
    )
