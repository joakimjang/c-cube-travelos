from __future__ import annotations

import pytest

pytestmark = [pytest.mark.integration, pytest.mark.asyncio]


async def test_dev_console_served_when_debug(client) -> None:
    r = await client.get("/demo")
    assert r.status_code == 200
    assert "text/html" in r.headers["content-type"]
    body = r.text
    assert "Dev Console" in body
    assert "Companion 앱 아님" in body  # scaffold, not the real app
    # it only ever calls public endpoints
    for path in ("/journeys/propose", "/products/", "/bookings", "/flights/search"):
        assert path in body


async def test_companion_v1_served_when_debug(client) -> None:
    r = await client.get("/companion")
    assert r.status_code == 200
    assert "text/html" in r.headers["content-type"]
    body = r.text
    assert "Journey Companion" in body
    assert "DEV SCAFFOLD" in body
    for path in ("/journeys/propose", "/products/", "/bookings"):
        assert path in body
    # docent / 길라잡이 tab wired to the content layer
    assert 'data-go="docent"' in body
    assert "/content/docent/" in body
    assert "/content/cities/" in body

    # served without caching so scaffold edits show on reload
    assert r.headers.get("cache-control") == "no-store"


async def test_dev_console_absent_when_not_debug(monkeypatch, session_factory, mock_registry) -> None:
    from backend.api.deps import registry_dep
    from backend.api.main import create_app
    from backend.core.config import settings
    from database.session import get_session

    monkeypatch.setattr(settings, "debug", False)
    app = create_app()
    app.dependency_overrides[registry_dep] = lambda: mock_registry
    app.dependency_overrides[get_session] = lambda: None

    from httpx import ASGITransport, AsyncClient

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        r = await c.get("/demo")
    assert r.status_code == 404
