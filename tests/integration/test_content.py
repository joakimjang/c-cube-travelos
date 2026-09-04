from __future__ import annotations

import base64
from datetime import date, timedelta

import pytest

pytestmark = [pytest.mark.integration, pytest.mark.asyncio]

# a 1x1 transparent PNG — enough to pass the route's magic-byte check
_PNG_1X1 = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk"
    "+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
)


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


async def test_ask_the_docent_is_grounded(client) -> None:
    r = await client.post(
        "/content/ask",
        json={"question": "how do i get up to the gallery?", "poi_ref": "poi:istanbul:hagia-sophia"},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["is_scaffold"] is True
    assert body["answer"] and "gallery" in body["answer"].lower()
    assert body["passages"] and all(p["source"] for p in body["passages"])  # attributed


async def test_ask_falls_back_to_city_guides(client) -> None:
    r = await client.post(
        "/content/ask",
        json={"question": "is bargaining expected when shopping?", "city": "Istanbul"},
    )
    body = r.json()
    assert body["answer"]
    assert any(p["kind"] == "guide" for p in body["passages"])


async def test_ask_no_match(client) -> None:
    r = await client.post(
        "/content/ask",
        json={"question": "quantum chromodynamics", "poi_ref": "poi:istanbul:hagia-sophia"},
    )
    assert r.json()["answer"] is None


async def test_ask_with_photo_is_grounded(client) -> None:
    r = await client.post(
        "/content/ask/photo",
        data={"poi_ref": "poi:istanbul:hagia-sophia", "locale": "ko"},
        files={"image": ("shot.png", _PNG_1X1, "image/png")},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["mode"] == "photo"
    assert body["is_scaffold"] is True
    assert body["subject"]  # inferred from docent context
    assert body["answer"] and body["passages"]
    assert all(p["source"] for p in body["passages"])  # attributed (spec §12)


async def test_ask_with_photo_honours_typed_caption(client) -> None:
    r = await client.post(
        "/content/ask/photo",
        data={"poi_ref": "poi:istanbul:hagia-sophia", "caption": "돔은 얼마나 커?", "locale": "ko"},
        files={"image": ("shot.png", _PNG_1X1, "image/png")},
    )
    body = r.json()
    assert body["mode"] == "photo"
    assert "dome" in body["answer"].lower()


async def test_ask_photo_rejects_non_image(client) -> None:
    r = await client.post(
        "/content/ask/photo",
        data={"poi_ref": "poi:istanbul:hagia-sophia"},
        files={"image": ("notes.txt", b"just text, not a picture", "text/plain")},
    )
    assert r.status_code == 415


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
