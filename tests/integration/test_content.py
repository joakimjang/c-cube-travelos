from __future__ import annotations

from datetime import date, timedelta

import pytest

pytestmark = [pytest.mark.integration, pytest.mark.asyncio]


async def test_list_pois(client) -> None:
    r = await client.get("/content/cities/Istanbul/pois")
    assert r.status_code == 200
    refs = {p["ref"] for p in r.json()}
    assert "poi:istanbul:hagia-sophia" in refs
    assert "travelshop:TS-IST-001" in next(
        p["seen_in_products"] for p in r.json() if p["ref"] == "poi:istanbul:hagia-sophia"
    )


async def test_docent_note_is_sourced_and_scaffold(client) -> None:
    r = await client.get("/content/docent/poi:istanbul:hagia-sophia")
    assert r.status_code == 200
    note = r.json()
    assert note["script"] and "dome" in note["script"].lower()
    assert note["sources"], "every docent claim must be attributed (spec §12)"
    assert note["is_scaffold"] is True
    assert note["media"] and note["media"][0]["vantage"]  # where to stand


async def test_docent_note_falls_back_to_english(client) -> None:
    r = await client.get("/content/docent/poi:istanbul:grand-bazaar?locale=fr")
    assert r.status_code == 200
    assert r.json()["locale"] == "en"


async def test_unknown_poi_404(client) -> None:
    assert (await client.get("/content/pois/poi:nowhere:nothing")).status_code == 404
    assert (await client.get("/content/docent/poi:nowhere:nothing")).status_code == 404


async def test_local_guide(client) -> None:
    topics = (await client.get("/content/cities/Istanbul/guide/topics")).json()["topics"]
    assert {"shopping", "food", "etiquette"} <= set(topics)

    food = (await client.get("/content/cities/Istanbul/guide/food")).json()
    assert food["entries"] and any("balık" in e["body"].lower() or "kebab" in e["body"].lower()
                                   for e in food["entries"])


async def test_journey_items_carry_docent_hook(client) -> None:
    dep = date.today() + timedelta(days=30)
    if dep.weekday() == 0:
        dep += timedelta(days=1)
    res = await client.post(
        "/journeys/propose",
        json={
            "destination": "Istanbul",
            "country": "TR",
            "start_date": dep.isoformat(),
            "duration_days": 3,
            "interests": ["culture", "history"],
        },
    )
    items = res.json()["proposal"]["items"]
    hooked = {it["product_id"]: it["docent_poi_ref"] for it in items if it["docent_poi_ref"]}
    assert hooked.get("travelshop:TS-IST-001") == "poi:istanbul:hagia-sophia"
