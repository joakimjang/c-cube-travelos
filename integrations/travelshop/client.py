"""Thin async HTTP client for TravelShop.

Skeleton only. Every request path is `TODO: VERIFY_EXTERNAL_API`. The client is
never constructed in `mock` mode (see `TravelShopMockAdapter`).
"""

from __future__ import annotations

from typing import Any

import httpx

from backend.core.logging import bind_supplier_call, get_logger
from integrations.travelshop.config import TravelShopConfig
from integrations.travelshop.errors import timeout_error, translate_http_error

log = get_logger("travelshop.client")


class TravelShopClient:
    def __init__(self, config: TravelShopConfig | None = None) -> None:
        self._cfg = config or TravelShopConfig()
        self._client: httpx.AsyncClient | None = None

    async def _http(self) -> httpx.AsyncClient:
        if self._client is None:
            if not self._cfg.api_key:
                raise RuntimeError("TravelShop live mode requires TRAVELSHOP_API_KEY")
            self._client = httpx.AsyncClient(
                base_url=self._cfg.base_url,
                timeout=self._cfg.timeout_seconds,
                headers={"Authorization": f"Bearer {self._cfg.api_key}"},
            )
        return self._client

    async def request(self, method: str, path: str, **kwargs: Any) -> dict:
        client = await self._http()
        import time

        started = time.perf_counter()
        try:
            resp = await client.request(method, path, **kwargs)
        except httpx.TimeoutException as exc:
            raise timeout_error(path) from exc
        latency = (time.perf_counter() - started) * 1000
        bind_supplier_call(
            supplier="travelshop",
            endpoint=path,
            status="ok" if resp.is_success else "error",
            latency_ms=latency,
            error_code=None if resp.is_success else str(resp.status_code),
        )
        if not resp.is_success:
            body = _safe_json(resp)
            raise translate_http_error(resp.status_code, body)
        return _safe_json(resp) or {}

    async def aclose(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None


def _safe_json(resp: httpx.Response) -> dict | None:
    try:
        data = resp.json()
        return data if isinstance(data, dict) else {"data": data}
    except ValueError:
        return None
