"""ContentService — read the docent / 길라잡이 layer.

DB-first, fixture fallback. `session` is optional so it can run in a
fixtures-only mode (tests, offline bundle building). Read-only here — content
authoring / ingestion is a separate later concern.
"""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.content import fixtures as fx
from backend.content.models import (
    DocentNote,
    GuideTopic,
    LocalGuide,
    PointOfInterest,
)
from database.models import DocentNoteRecord, LocalGuideRecord, PointOfInterestRecord


@dataclass
class ContentService:
    session: AsyncSession | None = None

    # ---- points of interest --------------------------------------- #
    async def get_poi(self, ref: str) -> PointOfInterest | None:
        if self.session is not None:
            row = await self.session.scalar(
                select(PointOfInterestRecord).where(PointOfInterestRecord.ref == ref)
            )
            if row is not None:
                return PointOfInterest.model_validate(row.payload)
        return fx.POI_BY_REF.get(ref)

    async def list_pois(self, city: str) -> list[PointOfInterest]:
        out: dict[str, PointOfInterest] = {
            p.ref: p for p in fx.POIS if p.city.lower() == city.lower()
        }
        if self.session is not None:
            rows = await self.session.scalars(
                select(PointOfInterestRecord).where(
                    PointOfInterestRecord.city.ilike(city)
                )
            )
            for r in rows:
                out[r.ref] = PointOfInterest.model_validate(r.payload)
        return list(out.values())

    # ---- docent notes -------------------------------------------- #
    async def get_docent_note(self, poi_ref: str, locale: str = "en") -> DocentNote | None:
        for loc in (locale, "en"):
            if self.session is not None:
                row = await self.session.scalar(
                    select(DocentNoteRecord).where(
                        DocentNoteRecord.poi_ref == poi_ref, DocentNoteRecord.locale == loc
                    )
                )
                if row is not None:
                    return DocentNote.model_validate(row.payload)
            hit = fx.DOCENT_BY_KEY.get((poi_ref, loc))
            if hit is not None:
                return hit
        return None

    # ---- local guide ------------------------------------------- #
    async def get_local_guide(
        self, city: str, topic: GuideTopic, locale: str = "en"
    ) -> LocalGuide | None:
        for loc in (locale, "en"):
            if self.session is not None:
                row = await self.session.scalar(
                    select(LocalGuideRecord).where(
                        LocalGuideRecord.city.ilike(city),
                        LocalGuideRecord.topic == topic.value,
                        LocalGuideRecord.locale == loc,
                    )
                )
                if row is not None:
                    return LocalGuide.model_validate(row.payload)
            hit = fx.GUIDE_BY_KEY.get((city.lower(), topic, loc))
            if hit is not None:
                return hit
        return None

    async def guide_topics(self, city: str) -> list[str]:
        found = {g.topic.value for g in fx.LOCAL_GUIDES if g.city.lower() == city.lower()}
        if self.session is not None:
            rows = await self.session.scalars(
                select(LocalGuideRecord.topic).where(LocalGuideRecord.city.ilike(city))
            )
            found.update(rows)
        return sorted(found)

    # ---- companion helper: enrich a journey with docent hooks ---- #
    async def docent_hooks_for_products(self, product_ids: list[str]) -> dict[str, str]:
        """product_id -> *primary* poi_ref (the first POI, in fixture order, that
        lists the product). A product's route may visit several POIs; this is the
        docent entry point for the journey card."""
        wanted = set(product_ids)
        hooks: dict[str, str] = {}
        for p in fx.POIS:
            for pid in p.seen_in_products:
                if pid in wanted:
                    hooks.setdefault(pid, p.ref)
        return hooks

    # ---- seeding (idempotent) --------------------------------- #
    async def seed(self) -> dict[str, int]:
        assert self.session is not None, "seed needs a session"
        n_poi = n_doc = n_guide = 0
        for p in fx.POIS:
            if not await self.session.scalar(
                select(PointOfInterestRecord).where(PointOfInterestRecord.ref == p.ref)
            ):
                self.session.add(
                    PointOfInterestRecord(
                        ref=p.ref, name=p.name, city=p.city, country=p.country,
                        category=p.category.value,
                        lat=p.location.lat if p.location else None,
                        lon=p.location.lon if p.location else None,
                        summary=p.summary, payload=p.model_dump(mode="json"),
                    )
                )
                n_poi += 1
        for d in fx.DOCENT_NOTES:
            if not await self.session.scalar(
                select(DocentNoteRecord).where(
                    DocentNoteRecord.poi_ref == d.poi_ref, DocentNoteRecord.locale == d.locale
                )
            ):
                self.session.add(
                    DocentNoteRecord(
                        poi_ref=d.poi_ref, locale=d.locale, headline=d.headline,
                        audio_url=d.audio_url, is_scaffold=d.is_scaffold,
                        payload=d.model_dump(mode="json"),
                    )
                )
                n_doc += 1
        for g in fx.LOCAL_GUIDES:
            if not await self.session.scalar(
                select(LocalGuideRecord).where(
                    LocalGuideRecord.city.ilike(g.city),
                    LocalGuideRecord.topic == g.topic.value,
                    LocalGuideRecord.locale == g.locale,
                )
            ):
                self.session.add(
                    LocalGuideRecord(
                        city=g.city, topic=g.topic.value, locale=g.locale,
                        is_scaffold=g.is_scaffold, payload=g.model_dump(mode="json"),
                    )
                )
                n_guide += 1
        await self.session.flush()
        return {"pois": n_poi, "docent_notes": n_doc, "local_guides": n_guide}
