"""Async HTTP client skeleton for ShareValue Smart Booking.

Not used in `mock` mode. Every path is `TODO: VERIFY_EXTERNAL_API`. The `pcc`
and `api_key` are server-side secrets and are never logged (redaction in
`backend.core.logging`).
"""

from __future__ import annotations

import time
from typing import Any

import httpx

from backend.core.logging import bind_supplier_call
from integrations.sharevalue.config import ShareValueConfig
from integrations.sharevalue.errors import timeout_error, translate_http_error


class ShareValueClient:
    def __init__(self, config: ShareValueConfig | None = None) -> None:
        self._cfg = config or ShareValueConfig()
        self._client: httpx.AsyncClient | None = None

    async def _http(self) -> httpx.AsyncClient:
        if self._client is None:
            if not self._cfg.api_key or not self._cfg.pcc:
                raise RuntimeError("ShareValue live mode requires SHAREVALUE_API_KEY and SHAREVALUE_PCC")
            self._client = httpx.AsyncClient(
                base_url=self._cfg.base_url,
                timeout=self._cfg.timeout_seconds,
                headers={"X-Api-Key": self._cfg.api_key, "X-PCC": self._cfg.pcc},
            )
        return self._client

    async def request(self, method: str, path: str, **kwargs: Any) -> dict:
        client = await self._http()
        started = time.perf_counter()
        try:
            resp = await client.request(method, path, **kwargs)
        except httpx.TimeoutException as exc:
            raise timeout_error(path) from exc
        bind_supplier_call(
            supplier="sharevalue",
            endpoint=path,
            status="ok" if resp.is_success else "error",
            latency_ms=(time.perf_counter() - started) * 1000,
            error_code=None if resp.is_success else str(resp.status_code),
        )
        if not resp.is_success:
            raise translate_http_error(resp.status_code, _safe_json(resp))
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
