from __future__ import annotations

import pytest

from backend.admin.service import _redact_dsn
from backend.core.telemetry import call_stats, recent_calls, record_supplier_call, reset

pytestmark = pytest.mark.unit


def test_redact_dsn_hides_credentials() -> None:
    assert _redact_dsn("postgresql+asyncpg://ccube:secret@db:5432/ccube") == (
        "postgresql+asyncpg://***@db:5432/ccube"
    )
    # nothing to hide
    assert _redact_dsn("sqlite+aiosqlite:///./x.db") == "sqlite+aiosqlite:///./x.db"


def test_telemetry_ring() -> None:
    reset()
    record_supplier_call(correlation_id="c1", supplier="travelshop", endpoint="search",
                         status="ok", latency_ms=12.0)
    record_supplier_call(correlation_id="c2", supplier="travelshop", endpoint="search",
                         status="timeout", latency_ms=15000.0, error_code="supplier_timeout")
    stats = call_stats()
    assert stats["total"] == 2
    assert stats["by_supplier"]["travelshop"]["errors"] == 1
    assert recent_calls(limit=1)[0]["correlation_id"] == "c2"
    reset()
