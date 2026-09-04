from __future__ import annotations

import pytest

from backend.content.fixtures import DOCENT_NOTES, LOCAL_GUIDES, POIS
from backend.content.models import GuideTopic
from backend.content.service import ContentService

pytestmark = pytest.mark.unit


def test_fixtures_are_wellformed() -> None:
    poi_refs = {p.ref for p in POIS}
    for d in DOCENT_NOTES:
        assert d.poi_ref in poi_refs
        assert d.is_scaffold is True
        assert d.script.strip()
    for g in LOCAL_GUIDES:
        assert g.entries
        assert isinstance(g.topic, GuideTopic)


async def test_service_fixture_mode_no_session() -> None:
    svc = ContentService(session=None)
    poi = await svc.get_poi("poi:istanbul:grand-bazaar")
    assert poi and poi.city == "Istanbul"

    note = await svc.get_docent_note("poi:istanbul:hagia-sophia", locale="de")
    assert note and note.locale == "en"  # fallback

    guide = await svc.get_local_guide("istanbul", GuideTopic.SHOPPING)
    assert guide and guide.entries

    hooks = await svc.docent_hooks_for_products(
        ["travelshop:TS-IST-001", "travelshop:NOPE"]
    )
    assert hooks == {"travelshop:TS-IST-001": "poi:istanbul:hagia-sophia"}


async def test_seed_is_idempotent(db_session) -> None:
    svc = ContentService(session=db_session)
    first = await svc.seed()
    assert first["pois"] == len(POIS)
    second = await svc.seed()
    assert second == {"pois": 0, "docent_notes": 0, "local_guides": 0}
