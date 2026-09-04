"""Docent / 길라잡이 content — read API (spec §25, synthesis §F).

Public read (a Companion client consumes it directly). Content is
`is_scaffold=true` until real sourcing/generation lands.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.content.models import DocentNote, GuideTopic, LocalGuide, PointOfInterest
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
