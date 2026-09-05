"""Traveller DNA (Section 11).

Preserves the Companion V1 concept: a 0-100 score per interest axis plus a few
qualitative travel traits. `dna_from_interview` is a deterministic seed so the
foundation runs without the AI service; the AI engine can override it later.
"""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field

DEFAULT_DNA_AXES: tuple[str, ...] = (
    "culture",
    "history",
    "food",
    "adventure",
    "relaxation",
    "nature",
    "nightlife",
    "shopping",
    "art",
    "wellness",
)


class TravelPace(str, Enum):
    SLOW = "slow"
    BALANCED = "balanced"
    PACKED = "packed"


class ComfortLevel(str, Enum):
    BUDGET = "budget"
    STANDARD = "standard"
    PREMIUM = "premium"
    LUXURY = "luxury"


class TravellerDNA(BaseModel):
    scores: dict[str, int] = Field(default_factory=dict)

    def top(self, n: int = 3) -> list[str]:
        return [k for k, _ in sorted(self.scores.items(), key=lambda kv: kv[1], reverse=True)[:n]]

    def normalized(self) -> dict[str, float]:
        total = sum(self.scores.values()) or 1
        return {k: v / total for k, v in self.scores.items()}


class TravellerProfile(BaseModel):
    traveller_id: str | None = None
    dna: TravellerDNA = Field(default_factory=TravellerDNA)
    travel_pace: TravelPace = TravelPace.BALANCED
    walking_level: int = Field(default=3, ge=1, le=5)
    comfort_level: ComfortLevel = ComfortLevel.STANDARD
    interests: list[str] = Field(default_factory=list)
    budget_total: float | None = None
    budget_currency: str = "USD"
    preferred_destinations: list[str] = Field(default_factory=list)
    travel_history: list[str] = Field(default_factory=list)

    # ---- richer interview signals (spec §11) — captured for display, quoting,
    # and SITE/Business hand-off. NOT yet used to filter/rank supplier products:
    # our mock inventory carries no reliable dietary/accessibility attributes,
    # and claiming a filter we can't back would violate "never invent" (§12).
    dream_types: list[str] = Field(default_factory=list)
    dream_other: str | None = None
    party_relation: str | None = None
    party_relation_other: str | None = None
    party_size: int = 1
    rooms: dict[str, int] = Field(default_factory=dict)
    rooms_other: str | None = None
    accessibility_needed: bool = False
    accessibility_notes: list[str] = Field(default_factory=list)
    accessibility_other: str | None = None
    special_occasion: str | None = None
    dietary: str | None = None
    dietary_other: str | None = None
    avoid: list[str] = Field(default_factory=list)
    avoid_other: str | None = None


def dna_from_interview(interests: list[str], *, emphasis: dict[str, int] | None = None) -> TravellerDNA:
    """Very small deterministic scorer. Real scoring is the AI engine's job."""
    emphasis = emphasis or {}
    chosen = {i.lower().strip() for i in interests}
    scores: dict[str, int] = {}
    for axis in DEFAULT_DNA_AXES:
        base = 55
        if axis in chosen:
            base = 90
        scores[axis] = max(0, min(100, base + emphasis.get(axis, 0)))
    return TravellerDNA(scores=scores)


# --------------------------------------------------------------------------- #
# "어떤 여행을 꿈꾸시나요?" -> DNA axes. Unrecognised / free-text answers apply
# no boost rather than guess one (never invent, §12) — they're still carried
# on the profile verbatim (`dream_other`) for display and later AI use.
# --------------------------------------------------------------------------- #
_DREAM_TO_AXES: dict[str, tuple[str, ...]] = {
    "adventure": ("adventure",),
    "activity": ("adventure", "nature"),
    "culture_history": ("culture", "history"),
    "food": ("food",),
    "relax": ("relaxation", "wellness"),
    "local_life": ("culture", "nature"),
    "bucket_list": (),
    "romantic": ("relaxation",),
    "family_safe": ("relaxation",),
    "shopping": ("shopping",),
    "other": (),
}


def axes_from_dream_types(dream_types: list[str]) -> list[str]:
    axes: list[str] = []
    for d in dream_types:
        for axis in _DREAM_TO_AXES.get(d.lower().strip(), ()):
            if axis not in axes:
                axes.append(axis)
    return axes


# a slower / more accessible trip for these; not a value judgement, just what
# the traveller told us (family/companion pace, or an explicit care need)
_SLOWS_THE_TRIP = {"spouse_kids", "parents_siblings", "pet"}
_LIFTS_COMFORT = {"spouse_kids"}
_ACTIVE_DREAMS = {"adventure", "activity"}
_WALK_AVERSE = {"long_walking", "hiking", "crowded_walk"}


def derive_traits(
    *,
    dream_types: list[str] | None = None,
    party_relation: str | None = None,
    avoid: list[str] | None = None,
    accessibility_needed: bool = False,
) -> tuple[TravelPace, int, ComfortLevel]:
    """Pace / walking / comfort from what the interview actually captured —
    replaces the old client-side "guess from companion type" table (a
    documented Companion gap). Still a deterministic stand-in for the AI
    engine, but grounded in the traveller's own answers rather than a lookup.
    """
    dream_types = dream_types or []
    avoid = avoid or []

    walking = 3
    if any(d in _ACTIVE_DREAMS for d in dream_types):
        walking += 1
    if any(a in _WALK_AVERSE for a in avoid):
        walking -= 2
    if party_relation in _SLOWS_THE_TRIP or accessibility_needed:
        walking -= 1
    walking = max(1, min(5, walking))

    if walking >= 4:
        pace = TravelPace.PACKED
    elif walking <= 2:
        pace = TravelPace.SLOW
    else:
        pace = TravelPace.BALANCED

    comfort = ComfortLevel.STANDARD
    if (
        accessibility_needed
        or party_relation in _LIFTS_COMFORT
        or "romantic" in dream_types
        or "family_safe" in dream_types
    ):
        comfort = ComfortLevel.PREMIUM

    return pace, walking, comfort
