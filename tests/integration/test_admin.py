from __future__ import annotations

from datetime import date, timedelta

import pytest

pytestmark = [pytest.mark.integration, pytest.mark.asyncio]


async def test_dashboard_html(client) -> None:
    r = await client.get("/admin")
    assert r.status_code == 200
    assert "TravelOS · Admin" in r.text
    assert "/admin/api/" in r.text


async def test_system_endpoint(client) -> None:
    r = await client.get("/admin/api/system")
    assert r.status_code == 200
    body = r.json()
    assert "feature_flags" in body
    assert set(body["feature_flags"]) == {"travelshop", "myrealtrip", "sharevalue"}
    dsn = body["database"]
    assert isinstance(dsn, str) and dsn
    if "@" in dsn:  # credentials, if any, are redacted
        assert "***@" in dsn


async def test_supplier_matrix(client) -> None:
    r = await client.get("/admin/api/suppliers")
    rows = r.json()["suppliers"]
    assert {s["source"] for s in rows} == {"travelshop", "myrealtrip", "sharevalue"}
    mrt = next(s for s in rows if s["source"] == "myrealtrip")
    assert mrt["capabilities"]["search"] is True
    assert mrt["capabilities"]["booking"] is False  # deep-link only


async def test_routing_and_commercial(client) -> None:
    routing = (await client.get("/admin/api/routing")).json()
    assert any(rule["category"] == "FLIGHT" for rule in routing["rules"])
    assert routing["resolution_samples"]

    commercial = (await client.get("/admin/api/commercial")).json()
    ex = commercial["worked_example_supplier_100_usd"]
    assert float(ex["customer_price"]) > 100  # markup applied


async def test_coverage_probes_run_live(client) -> None:
    r = await client.get("/admin/api/coverage")
    body = r.json()
    probes = {c["item"]: c for c in body["probes"]}

    # every probe carries a 3-level status
    assert all(p["status"] in {"ok", "degraded", "error", "info"} for p in probes.values())

    assert probes["Unified search returns normalized products"]["status"] == "ok"
    assert probes["Flight model returns normalized offers"]["status"] == "ok"
    assert probes["Commercial layer applied (markup/fees)"]["status"] == "ok"

    # summary + phase map
    assert body["summary"]["ok"] >= 3
    assert body["action_required"] == body["summary"]["error"]
    assert any(p["phase"].startswith("0") for p in body["phases"])


async def test_degraded_probe_carries_checklist(client) -> None:
    """Local test config has no Redis -> 'Cache backend' is degraded with guidance."""
    body = (await client.get("/admin/api/coverage")).json()
    cache = next(p for p in body["probes"] if p["item"] == "Cache backend")
    assert cache["status"] == "degraded"
    assert cache["error"]  # what's wrong
    assert cache["checklist"]  # 점검 항목 — how to fix

    live = next(p for p in body["probes"] if p["item"] == "Live supplier integrations")
    assert live["status"] == "degraded"
    assert any("VERIFY_EXTERNAL_API" in step or "§34" in step for step in [live["error"], *live["checklist"]])


async def test_bookings_and_telemetry_reflect_activity(client) -> None:
    # empty first
    assert (await client.get("/admin/api/bookings")).json()["count"] == 0

    dep = date.today() + timedelta(days=21)
    if dep.weekday() == 0:
        dep += timedelta(days=1)
    booked = await client.post(
        "/bookings",
        json={
            "source": "travelshop",
            "product_id": "travelshop:TS-IST-001",
            "product_type": "TOUR",
            "title": "Old City Istanbul",
            "travellers": 2,
            "travel_date": dep.isoformat(),
        },
        headers={"Idempotency-Key": "admin-test-1"},
    )
    assert booked.status_code == 201

    bk = (await client.get("/admin/api/bookings")).json()
    assert bk["count"] == 1
    assert bk["bookings"][0]["confirmed"] is True
    assert bk["bookings"][0]["events"]

    tele = (await client.get("/admin/api/telemetry")).json()
    assert tele["stats"]["total"] >= 1
    assert any(c["supplier"] == "travelshop" for c in tele["recent"])


async def test_admin_requires_token_when_not_debug(monkeypatch, session_factory, mock_registry) -> None:
    from httpx import ASGITransport, AsyncClient

    from backend.api.deps import registry_dep
    from backend.api.main import create_app
    from backend.auth.models import Role
    from backend.auth.security import create_access_token
    from backend.core.config import settings
    from database.session import get_session

    monkeypatch.setattr(settings, "debug", False)
    app = create_app()
    app.dependency_overrides[registry_dep] = lambda: mock_registry

    async def _sess():
        async with session_factory() as s:
            yield s

    app.dependency_overrides[get_session] = _sess

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        assert (await c.get("/admin/api/system")).status_code == 401
        token, _ = create_access_token(subject="u1", email="a@b.io", role=Role.ADMIN)
        ok = await c.get("/admin/api/system", headers={"Authorization": f"Bearer {token}"})
        assert ok.status_code == 200
        cust, _ = create_access_token(subject="u2", email="c@d.io", role=Role.CUSTOMER)
        forbidden = await c.get("/admin/api/system", headers={"Authorization": f"Bearer {cust}"})
        assert forbidden.status_code == 403
