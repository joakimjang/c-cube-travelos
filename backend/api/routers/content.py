"""Docent / 길라잡이 content — read API (spec §25, synthesis §F).

Public read (a Companion client consumes it directly). Content is
`is_scaffold=true` until real sourcing/generation lands.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.content.models import (
    AskRequest,
    AskResponse,
    DocentNote,
    GuideTopic,
    LocalGuide,
    PointOfInterest,
)
from backend.content.service import ContentService
from database.session import get_session

router = APIRouter(prefix="/content", tags=["content"])


def _svc(session: AsyncSession = Depends(get_session)) -> ContentService:
    return ContentService(session=session)


@router.get("/cities/{city}/pois", response_model=list[PointOfInterest])
async def list_pois(city: str, svc: ContentService = Depends(_svc)) -> list[PointOfInterest]:
    return await svc.list_pois(city)


@router.get("/pois/{ref:path}", response_model=PointOfInterest)
async def get_poi(ref: str, svc: ContentService = Depends(_svc)) -> PointOfInterest:
    poi = await svc.get_poi(ref)
    if poi is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "point of interest not found")
    return poi


@router.get("/docent/{poi_ref:path}", response_model=DocentNote)
async def get_docent_note(
    poi_ref: str,
    locale: str = Query("en"),
    svc: ContentService = Depends(_svc),
) -> DocentNote:
    note = await svc.get_docent_note(poi_ref, locale)
    if note is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "no docent note for this POI")
    return note


@router.get("/cities/{city}/guide/topics")
async def guide_topics(city: str, svc: ContentService = Depends(_svc)) -> dict:
    return {"city": city, "topics": await svc.guide_topics(city)}


@router.post("/ask", response_model=AskResponse)
async def ask_the_docent(body: AskRequest, svc: ContentService = Depends(_svc)) -> AskResponse:
    """Grounded Q&A — answers come verbatim from attributed content (spec §12).

    SCAFFOLD: keyword retrieval; the LLM that composes an answer from the
    passages is a later seam.
    """
    return await svc.ask(
        body.question, poi_ref=body.poi_ref, city=body.city, locale=body.locale
    )


_MAX_IMAGE_BYTES = 8 * 1024 * 1024
_IMAGE_MAGIC = (b"\xff\xd8\xff", b"\x89PNG\r\n\x1a\n", b"GIF87a", b"GIF89a", b"RIFF")


@router.post("/ask/photo", response_model=AskResponse)
async def ask_the_docent_with_photo(
    image: UploadFile = File(..., description="a photo the traveller just took"),
    poi_ref: str | None = Form(None),
    city: str | None = Form(None),
    caption: str | None = Form(None),
    locale: str = Form("en"),
    svc: ContentService = Depends(_svc),
) -> AskResponse:
    """A traveller uploads a picture of what's in front of them; we surface
    what visitors here most often wonder about (grounded, attributed — §12).

    SCAFFOLD: the image is validated then discarded. The vision step that
    identifies the subject and answers about *it* is a later seam.
    """
    ctype = image.content_type or ""
    if ctype and not ctype.startswith("image/"):
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "expected an image")
    data = await image.read()
    if not data:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "empty upload")
    if len(data) > _MAX_IMAGE_BYTES:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "image too large (max 8 MB)")
    if not data.startswith(_IMAGE_MAGIC):
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "not a recognised image")
    return await svc.ask_photo(poi_ref=poi_ref, city=city, locale=locale, caption=caption)


@router.get("/cities/{city}/guide/{topic}", response_model=LocalGuide)
async def get_local_guide(
    city: str,
    topic: GuideTopic,
    locale: str = Query("en"),
    svc: ContentService = Depends(_svc),
) -> LocalGuide:
    guide = await svc.get_local_guide(city, topic, locale)
    if guide is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "no guide for this city/topic")
    return guide
