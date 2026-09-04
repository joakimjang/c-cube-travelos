"""In-process telemetry ring buffers for the admin dashboard.

Section 19 requires every supplier call to be logged with a fixed field set.
Those lines go to structlog for real observability; this module *also* keeps the
last N of them in memory so the admin dashboard has something to show without a
log pipeline or DB writes. Nothing sensitive is stored (same field set as the
Section 19 log line).
"""

from __future__ import annotations

import time
from collections import deque
from dataclasses import asdict, dataclass, field
from threading import Lock

_MAX = 300


@dataclass(frozen=True)
class SupplierCallRecord:
    ts: float
    correlation_id: str
    supplier: str
    endpoint: str
    status: str
    latency_ms: float
    error_code: str | None = None

    def as_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass
class _Store:
    calls: deque[SupplierCallRecord] = field(default_factory=lambda: deque(maxlen=_MAX))
    lock: Lock = field(default_factory=Lock)

    started_at: float = field(default_factory=time.time)
    counters: dict[str, int] = field(default_factory=dict)


_store = _Store()


def record_supplier_call(
    *,
    correlation_id: str,
    supplier: str,
    endpoint: str,
    status: str,
    latency_ms: float,
    error_code: str | None = None,
) -> None:
    rec = SupplierCallRecord(
        ts=time.time(),
        correlation_id=correlation_id,
        supplier=supplier,
        endpoint=endpoint,
        status=status,
        latency_ms=round(latency_ms, 1),
        error_code=error_code,
    )
    with _store.lock:
        _store.calls.appendleft(rec)
        _store.counters[status] = _store.counters.get(status, 0) + 1


def recent_calls(limit: int = 100, supplier: str | None = None) -> list[dict[str, object]]:
    with _store.lock:
        items = list(_store.calls)
    if supplier:
        items = [c for c in items if c.supplier == supplier]
    return [c.as_dict() for c in items[:limit]]


@dataclass
class _SupplierAgg:
    count: int = 0
    errors: int = 0
    _latency_sum: float = 0.0

    def add(self, latency_ms: float, ok: bool) -> None:
        self.count += 1
        self._latency_sum += latency_ms
        if not ok:
            self.errors += 1

    def as_dict(self) -> dict[str, float | int]:
        n = self.count or 1
        return {
            "count": self.count,
            "errors": self.errors,
            "avg_latency_ms": round(self._latency_sum / n, 1),
        }


def call_stats() -> dict[str, object]:
    with _store.lock:
        items = list(_store.calls)
        counters = dict(_store.counters)
        started = _store.started_at
    agg: dict[str, _SupplierAgg] = {}
    for c in items:
        agg.setdefault(c.supplier, _SupplierAgg()).add(c.latency_ms, c.status == "ok")
    return {
        "total": len(items),
        "by_status": counters,
        "by_supplier": {k: v.as_dict() for k, v in agg.items()},
        "uptime_seconds": round(time.time() - started, 1),
    }


def reset() -> None:
    with _store.lock:
        _store.calls.clear()
        _store.counters.clear()
        _store.started_at = time.time()
