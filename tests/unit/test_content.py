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


async def test_ask_retrieval_ranks_and_attributes() -> None:
    from backend.content.models import GuideTopic
    from backend.content.qa import answer_question

    note = next(d for d in DOCENT_NOTES if d.poi_ref == "poi:istanbul:hagia-sophia")
    res = answer_question("what is the dome made to look like?", note=note, guides=[], poi=None)
    assert res.answer and "dome" in res.answer.lower()
    assert res.passages and all(p.source for p in res.passages)
    assert res.is_scaffold is True

    # no signal -> no answer, no hallucination
    empty = answer_question("unrelated gibberish xyzzy", note=note, guides=[], poi=None)
    assert empty.answer is None

    # guide-only path
    svc = ContentService(session=None)
    guide = await svc.get_local_guide("istanbul", GuideTopic.FOOD)
    res2 = answer_question("how do locals eat kebab?", note=None, guides=[guide], poi=None)
    assert res2.passages and res2.passages[0].kind == "guide"


def test_answer_photo_is_grounded_and_attributed() -> None:
    from backend.content.qa import answer_photo

    note = next(d for d in DOCENT_NOTES if d.poi_ref == "poi:istanbul:hagia-sophia")
    poi = next(p for p in POIS if p.ref == "poi:istanbul:hagia-sophia")

    res = answer_photo(note=note, guides=[], poi=poi)
    assert res.mode == "photo"
    assert res.subject == poi.name
    assert res.is_scaffold is True
    assert res.answer and res.passages
    assert all(p.source for p in res.passages)  # nothing unattributed (§12)

    # a typed caption steers the retrieval
    steered = answer_photo(note=note, guides=[], poi=poi, caption="what about the dome?")
    assert steered.mode == "photo"
    assert "dome" in steered.answer.lower()


async def test_seed_is_idempotent(db_session) -> None:
    svc = ContentService(session=db_session)
    first = await svc.seed()
    assert first["pois"] == len(POIS)
    second = await svc.seed()
    assert second == {"pois": 0, "docent_notes": 0, "local_guides": 0}
