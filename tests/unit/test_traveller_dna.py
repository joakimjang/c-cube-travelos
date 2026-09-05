from __future__ import annotations

import pytest

from backend.travellers.dna import (
    ComfortLevel,
    TravelPace,
    axes_from_dream_types,
    derive_traits,
    dna_from_interview,
)

pytestmark = pytest.mark.unit


def test_dna_from_interview_boosts_chosen_axes() -> None:
    dna = dna_from_interview(["culture", "food"])
    assert dna.scores["culture"] == 90
    assert dna.scores["food"] == 90
    assert dna.scores["shopping"] == 55  # untouched axis stays at baseline


def test_axes_from_dream_types_maps_known_and_ignores_unknown() -> None:
    axes = axes_from_dream_types(["adventure", "food", "bucket_list", "not_a_real_type"])
    assert set(axes) == {"adventure", "food"}  # bucket_list / unknown -> no invented boost


def test_axes_from_dream_types_dedupes_across_overlapping_dreams() -> None:
    axes = axes_from_dream_types(["culture_history", "local_life"])
    assert axes.count("culture") == 1


def test_derive_traits_default_is_balanced() -> None:
    pace, walking, comfort = derive_traits()
    assert pace == TravelPace.BALANCED
    assert walking == 3
    assert comfort == ComfortLevel.STANDARD


def test_derive_traits_active_dreams_raise_walking_and_pace() -> None:
    pace, walking, _comfort = derive_traits(dream_types=["adventure"])
    assert walking == 4
    assert pace == TravelPace.PACKED


def test_derive_traits_walk_averse_lowers_walking_and_pace() -> None:
    pace, walking, _comfort = derive_traits(avoid=["long_walking", "hiking"])
    assert walking == 1  # clamped
    assert pace == TravelPace.SLOW


def test_derive_traits_family_and_accessibility_slow_and_lift_comfort() -> None:
    pace, walking, comfort = derive_traits(party_relation="spouse_kids", accessibility_needed=True)
    # relation and accessibility share one -1 (not double-penalised for both)
    assert walking == 2
    assert pace == TravelPace.SLOW
    assert comfort == ComfortLevel.PREMIUM


def test_derive_traits_romantic_or_family_safe_lifts_comfort_without_relation() -> None:
    _, _, comfort = derive_traits(dream_types=["romantic"])
    assert comfort == ComfortLevel.PREMIUM
    _, _, comfort2 = derive_traits(dream_types=["family_safe"])
    assert comfort2 == ComfortLevel.PREMIUM
    _, _, comfort3 = derive_traits(dream_types=["shopping"])
    assert comfort3 == ComfortLevel.STANDARD


def test_derive_traits_never_goes_out_of_bounds() -> None:
    # every walking-lowering signal at once should still clamp to [1, 5]
    _, walking, _ = derive_traits(
        avoid=["long_walking", "hiking", "crowded_walk"],
        party_relation="pet",
        accessibility_needed=True,
    )
    assert 1 <= walking <= 5
