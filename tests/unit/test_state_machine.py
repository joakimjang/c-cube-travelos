from __future__ import annotations

from itertools import pairwise

import pytest

from backend.booking.state_machine import (
    BookingState,
    InvalidTransition,
    assert_transition,
    can_transition,
    is_confirmed_state,
)

pytestmark = pytest.mark.unit


def test_happy_path_sequence() -> None:
    path = [
        BookingState.DRAFT,
        BookingState.PRICE_CHECK,
        BookingState.AVAILABLE,
        BookingState.BOOKING_PENDING,
        BookingState.CONFIRMED,
        BookingState.VOUCHER_ISSUED,
        BookingState.COMPLETED,
    ]
    for a, b in pairwise(path):
        assert can_transition(a, b), f"{a} -> {b} should be legal"


def test_illegal_jump_raises() -> None:
    with pytest.raises(InvalidTransition):
        assert_transition(BookingState.DRAFT, BookingState.CONFIRMED)


def test_price_changed_can_recheck() -> None:
    assert can_transition(BookingState.PRICE_CHECK, BookingState.PRICE_CHANGED)
    assert can_transition(BookingState.PRICE_CHANGED, BookingState.PRICE_CHECK)


def test_confirmed_states() -> None:
    assert is_confirmed_state(BookingState.CONFIRMED)
    assert is_confirmed_state(BookingState.TICKETED)
    assert not is_confirmed_state(BookingState.BOOKING_PENDING)
    assert not is_confirmed_state(BookingState.PRICE_CHANGED)


def test_terminal_states_have_no_exits() -> None:
    assert not can_transition(BookingState.COMPLETED, BookingState.DRAFT)
    assert not can_transition(BookingState.REFUNDED, BookingState.CONFIRMED)


def test_change_request_lane_returns_to_confirmed() -> None:
    # 변경요청 관리 — distinct from cancellation, always re-confirms (synthesis §A5)
    for start in (BookingState.CONFIRMED, BookingState.TICKETED, BookingState.VOUCHER_ISSUED):
        assert can_transition(start, BookingState.CHANGE_REQUESTED)
    assert can_transition(BookingState.CHANGE_REQUESTED, BookingState.CHANGE_PRICED)
    assert can_transition(BookingState.CHANGE_PRICED, BookingState.CONFIRMED)
    assert can_transition(BookingState.CHANGE_REQUESTED, BookingState.CHANGE_REJECTED)
    assert can_transition(BookingState.CHANGE_REJECTED, BookingState.CONFIRMED)
    # the change lane must not be a back door to cancellation
    assert not can_transition(BookingState.CHANGE_REQUESTED, BookingState.CANCELLED)
