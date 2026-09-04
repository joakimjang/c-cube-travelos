"""Content-layer domain models (Pydantic). Persistence lives in
`database/models/content.py`; this is the transport / service shape.
"""

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class POICategory(str, Enum):
    MONUMENT = "MONUMENT"
    MUSEUM = "MUSEUM"
    RELIGIOUS = "RELIGIOUS"
    MARKET = "MARKET"
    NATURE = "NATURE"
    VIEWPOINT = "VIEWPOINT"
    NEIGHBOURHOOD = "NEIGHBOURHOOD"
    STREET_FOOD = "STREET_FOOD"
    OTHER = "OTHER"


class GuideTopic(str, Enum):
    SHOPPING = "shopping"
    FOOD = "food"
    WAYFINDING = "wayfinding"
    ETIQUETTE = "etiquette"
    CUSTOMS = "customs"
    SAFETY = "safety"
    MONEY = "money"
    TRANSPORT = "transport"


class GeoPoint(BaseModel):
    lat: float
    lon: float


class PointOfInterest(BaseModel):
    """A place / object / moment the Companion narrates. Not a bookable product."""

    ref: str = Field(description="stable C-Cube POI ref, e.g. 'poi:istanbul:hagia-sophia'")
    name: str
    city: str
    country: str | None = None
    geo_path: list[str] = Field(default_factory=list)
    category: POICategory = POICategory.OTHER
    location: GeoPoint | None = None
    #: source product ids this POI commonly appears in (for linking, not ownership)
    seen_in_products: list[str] = Field(default_factory=list)
    summary: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class Attribution(BaseModel):
    """Every docent claim is sourced — the AI engine never invents facts (§12)."""

    text: str
    source: str = Field(description="publication / dataset / expert name")
    url: str | None = None


class DocentMedia(BaseModel):
    kind: str = Field(description="'photo' | 'diagram' | 'audio'")
    url: str
    caption: str | None = None
    #: where to stand / look for this shot — the docent instruction
    vantage: str | None = None


class ReviewExcerpt(BaseModel):
    """Curated traveller account (체험담) — short, attributed, on-topic."""

    text: str
    author: str | None = None
    source: str | None = Field(default=None, description="Google / TripAdvisor / C-Cube")
    rating: float | None = None


class DocentNote(BaseModel):
    """The docent script for one POI in one locale."""

    poi_ref: str
    locale: str = "en"
    headline: str
    #: the spoken/read script — "stand here, look at that, here's why it matters"
    script: str
    highlights: list[str] = Field(default_factory=list)
    #: things visitors miss / common misconceptions
    dont_miss: list[str] = Field(default_factory=list)
    audio_url: str | None = None
    duration_seconds: int | None = None
    media: list[DocentMedia] = Field(default_factory=list)
    review_excerpts: list[ReviewExcerpt] = Field(default_factory=list)
    sources: list[Attribution] = Field(default_factory=list)
    #: SCAFFOLD_CONTENT while real sourcing/generation is pending
    is_scaffold: bool = True


class GuideEntry(BaseModel):
    title: str
    body: str
    tips: list[str] = Field(default_factory=list)
    sources: list[Attribution] = Field(default_factory=list)


class LocalGuide(BaseModel):
    """길라잡이 content for one (city, topic)."""

    city: str
    topic: GuideTopic
    locale: str = "en"
    intro: str | None = None
    entries: list[GuideEntry] = Field(default_factory=list)
    is_scaffold: bool = True


# --------------------------------------------------------------------------- #
# "Ask the docent" — grounded Q&A (spec §12: never invent, always attribute)
# --------------------------------------------------------------------------- #
class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=500)
    poi_ref: str | None = None
    city: str | None = None
    locale: str = "en"


class AnswerPassage(BaseModel):
    text: str
    source: str = Field(description="which content item this came from")
    kind: str = Field(description="docent | highlight | dont_miss | guide | review | poi")


class AskResponse(BaseModel):
    question: str
    #: scaffold: the best-matching passage, verbatim. The LLM synthesis that
    #: composes an answer FROM `passages` is a later seam (TODO: VERIFY_EXTERNAL_API).
    answer: str | None = None
    passages: list[AnswerPassage] = Field(default_factory=list)
    followups: list[str] = Field(default_factory=list)
    #: "text" for a typed/spoken question, "photo" for an uploaded picture
    mode: str = "text"
    #: what the picture most likely shows (scaffold: inferred from the current
    #: docent context, not from the pixels — vision is a later seam)
    subject: str | None = None
    #: True while retrieval is keyword-based and no LLM composes the answer
    is_scaffold: bool = True
