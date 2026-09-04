"""Holds the live set of supplier adapters.

The registry is the *only* place that decides mock-vs-live and honours the
`ENABLE_*` feature flags (Rule 8). Services ask the registry for an adapter;
they never import `integrations.travelshop` etc. directly.
"""

from __future__ import annotations

from backend.core.config import Settings, SupplierMode
from backend.core.config import settings as default_settings
from backend.core.logging import get_logger
from integrations.base import SupplierAdapter
from integrations.base.models import SupplierSource

log = get_logger("supplier_registry")


class SupplierRegistry:
    def __init__(self, adapters: dict[SupplierSource, SupplierAdapter] | None = None) -> None:
        self._adapters: dict[SupplierSource, SupplierAdapter] = adapters or {}

    def register(self, adapter: SupplierAdapter) -> None:
        self._adapters[adapter.source] = adapter

    def get(self, source: SupplierSource) -> SupplierAdapter | None:
        return self._adapters.get(source)

    def require(self, source: SupplierSource) -> SupplierAdapter:
        adapter = self._adapters.get(source)
        if adapter is None:
            raise KeyError(f"no adapter registered / enabled for {source.value}")
        return adapter

    def sources(self) -> list[SupplierSource]:
        return list(self._adapters)

    def with_capability(self, capability: str) -> list[SupplierAdapter]:
        return [a for a in self._adapters.values() if a.capabilities.supports(capability)]

    def __contains__(self, source: object) -> bool:
        return source in self._adapters


def _build_adapters(cfg: Settings) -> dict[SupplierSource, SupplierAdapter]:
    """Construct exactly the adapters the flags/mode allow."""
    from integrations.myrealtrip.adapter import MyRealTripAdapter, MyRealTripMockAdapter
    from integrations.sharevalue.adapter import ShareValueAirAdapter, ShareValueAirMockAdapter
    from integrations.travelshop.adapter import TravelShopAdapter, TravelShopMockAdapter

    mock = cfg.supplier_mode is SupplierMode.MOCK
    spec: list[tuple[SupplierSource, bool, type, type]] = [
        (SupplierSource.TRAVELSHOP, cfg.enable_travelshop, TravelShopMockAdapter, TravelShopAdapter),
        (SupplierSource.MYREALTRIP, cfg.enable_myrealtrip, MyRealTripMockAdapter, MyRealTripAdapter),
        (
            SupplierSource.SHAREVALUE,
            cfg.enable_sharevalue,
            ShareValueAirMockAdapter,
            ShareValueAirAdapter,
        ),
    ]

    out: dict[SupplierSource, SupplierAdapter] = {}
    for source, enabled, mock_cls, live_cls in spec:
        if not enabled:
            log.info("supplier_disabled", supplier=source.value)
            continue
        cls = mock_cls if mock else live_cls
        out[source] = cls()
        log.info("supplier_enabled", supplier=source.value, mode="mock" if mock else "live")
    return out


_registry: SupplierRegistry | None = None


def get_registry() -> SupplierRegistry:
    global _registry
    if _registry is None:
        _registry = SupplierRegistry(_build_adapters(default_settings))
    return _registry


def reset_registry(registry: SupplierRegistry | None = None) -> None:
    """Test hook — swap in a registry of fakes, or force a rebuild."""
    global _registry
    _registry = registry
