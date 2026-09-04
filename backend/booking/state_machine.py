"""Booking state machine (Section 9).

    DRAFT -> PRICE_CHECK -> AVAILABLE -> BOOKING_PENDING -> CONFIRMED
          -> TICKETED / VOUCHER_ISSUED -> COMPLETED

A confirmed booking can also enter the **change-request lane** (ShareValue
Smart BM 변경요청 관리 — a first-class flow, distinct from cancellation;
synthesis §A5):

    CONFIRMED -> CHANGE_REQUESTED -> CHANGE_PRICED -> CONFIRMED   (re-confirm)
                                 -> CHANGE_REJECTED -> CONFIRMED   (withdrawn)

Any state can branch to a failure state. `is_confirmed_state` gates the rule
"no UI may show 예약 확정 unless the backend has a confirmed supplier booking
reference".
"""

from __future__ import annotations

from enum import Enum


class BookingState(str, Enum):
    DRAFT = "DRAFT"
    PRICE_CHECK = "PRICE_CHECK"
    AVAILABLE = "AVAILABLE"
    BOOKING_PENDING = "BOOKING_PENDING"
    CONFIRMED = "CONFIRMED"
    TICKETED = "TICKETED"
    VOUCHER_ISSUED = "VOUCHER_ISSUED"
    COMPLETED = "COMPLETED"

    # failure / terminal-ish
    PRICE_CHANGED = "PRICE_CHANGED"
    SOLD_OUT = "SOLD_OUT"
    BOOKING_FAILED = "BOOKING_FAILED"
    PAYMENT_FAILED = "PAYMENT_FAILED"
    CANCEL_REQUESTED = "CANCEL_REQUESTED"
    CANCELLED = "CANCELLED"
    REFUND_PENDING = "REFUND_PENDING"
    REFUNDED = "REFUNDED"

    # change-request lane (변경요청 관리) — distinct from cancellation
    CHANGE_REQUESTED = "CHANGE_REQUESTED"
    CHANGE_PRICED = "CHANGE_PRICED"
    CHANGE_REJECTED = "CHANGE_REJECTED"


_FAILURE_FROM_ACTIVE = {
    BookingState.PRICE_CHANGED,
    BookingState.SOLD_OUT,
    BookingState.BOOKING_FAILED,
    BookingState.PAYMENT_FAILED,
}

_TRANSITIONS: dict[BookingState, set[BookingState]] = {
    BookingState.DRAFT: {BookingState.PRICE_CHECK, BookingState.CANCELLED},
    BookingState.PRICE_CHECK: {
        BookingState.AVAILABLE,
        BookingState.PRICE_CHANGED,
        BookingState.SOLD_OUT,
    },
    BookingState.AVAILABLE: {BookingState.BOOKING_PENDING, BookingState.PRICE_CHANGED,
                             BookingState.SOLD_OUT, BookingState.CANCELLED},
    BookingState.BOOKING_PENDING: {
        BookingState.CONFIRMED,
        BookingState.BOOKING_FAILED,
        BookingState.PAYMENT_FAILED,
        BookingState.SOLD_OUT,
    },
    BookingState.CONFIRMED: {
        BookingState.TICKETED,
        BookingState.VOUCHER_ISSUED,
        BookingState.CANCEL_REQUESTED,
        BookingState.CHANGE_REQUESTED,
    },
    BookingState.TICKETED: {
        BookingState.COMPLETED,
        BookingState.CANCEL_REQUESTED,
        BookingState.CHANGE_REQUESTED,
    },
    BookingState.VOUCHER_ISSUED: {
        BookingState.COMPLETED,
        BookingState.CANCEL_REQUESTED,
        BookingState.CHANGE_REQUESTED,
    },
    BookingState.COMPLETED: set(),
    # failure / cancellation lanes
    BookingState.PRICE_CHANGED: {BookingState.PRICE_CHECK, BookingState.CANCELLED},
    BookingState.SOLD_OUT: {BookingState.CANCELLED},
    BookingState.BOOKING_FAILED: {BookingState.PRICE_CHECK, BookingState.CANCELLED},
    BookingState.PAYMENT_FAILED: {BookingState.BOOKING_PENDING, BookingState.CANCELLED},
    BookingState.CANCEL_REQUESTED: {BookingState.CANCELLED, BookingState.REFUND_PENDING},
    BookingState.REFUND_PENDING: {BookingState.REFUNDED},
    BookingState.CANCELLED: {BookingState.REFUND_PENDING, BookingState.REFUNDED},
    BookingState.REFUNDED: set(),
    # change-request lane — always lands back on CONFIRMED
    BookingState.CHANGE_REQUESTED: {
        BookingState.CHANGE_PRICED,
        BookingState.CHANGE_REJECTED,
    },
    BookingState.CHANGE_PRICED: {BookingState.CONFIRMED, BookingState.CHANGE_REJECTED},
    BookingState.CHANGE_REJECTED: {BookingState.CONFIRMED},
}

_CONFIRMED_STATES = {
    BookingState.CONFIRMED,
    BookingState.TICKETED,
    BookingState.VOUCHER_ISSUED,
    BookingState.COMPLETED,
}


class InvalidTransition(Exception):
    def __init__(self, current: BookingState, target: BookingState) -> None:
        super().__init__(f"illegal booking transition {current.value} -> {target.value}")
        self.current = current
        self.target = target


def can_transition(current: BookingState, target: BookingState) -> bool:
    return target in _TRANSITIONS.get(current, set())


def assert_transition(current: BookingState, target: BookingState) -> None:
    if not can_transition(current, target):
        raise InvalidTransition(current, target)


def is_confirmed_state(state: BookingState) -> bool:
    """True only when a real supplier booking reference must already exist."""
    return state in _CONFIRMED_STATES
