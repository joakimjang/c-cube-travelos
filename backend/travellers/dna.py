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
