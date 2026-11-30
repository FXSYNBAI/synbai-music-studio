"""Subscription states and fail-closed transition rules."""

from __future__ import annotations

from enum import Enum


class EntitlementState(str, Enum):
    """Canonical subscription states shared by service and client."""

    ACTIVE = "active"
    TRIAL = "trial"
    GRACE = "grace"
    EXPIRED = "expired"
    CANCELLED = "cancelled"
    REFUNDED = "refunded"
    CHARGEBACK = "chargeback"
    SUSPENDED = "suspended"


_ALLOWED = {
    EntitlementState.TRIAL: {EntitlementState.ACTIVE, EntitlementState.EXPIRED},
    EntitlementState.ACTIVE: {
        EntitlementState.GRACE, EntitlementState.EXPIRED,
        EntitlementState.CANCELLED, EntitlementState.REFUNDED,
        EntitlementState.CHARGEBACK, EntitlementState.SUSPENDED,
    },
    EntitlementState.GRACE: {
        EntitlementState.ACTIVE, EntitlementState.EXPIRED,
        EntitlementState.CANCELLED, EntitlementState.SUSPENDED,
    },
    EntitlementState.SUSPENDED: {
        EntitlementState.ACTIVE, EntitlementState.EXPIRED,
        EntitlementState.CANCELLED,
    },
    EntitlementState.EXPIRED: {EntitlementState.ACTIVE},
    EntitlementState.CANCELLED: {EntitlementState.ACTIVE},
    EntitlementState.REFUNDED: set(),
    EntitlementState.CHARGEBACK: set(),
}


def can_transition(current: EntitlementState, target: EntitlementState) -> bool:
    """Return whether a server-side event may move between two states."""
    return current == target or target in _ALLOWED[current]


def permits_generation(state: EntitlementState) -> bool:
    """Allow new generation only for active, trial, or offline grace states."""
    return state in {
        EntitlementState.ACTIVE, EntitlementState.TRIAL, EntitlementState.GRACE
    }
