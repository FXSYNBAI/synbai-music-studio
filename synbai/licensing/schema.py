"""Validated entitlement records without direct personal identifiers."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Any

from synbai.licensing.states import EntitlementState


def parse_time(value: str) -> datetime:
    """Parse an ISO-8601 UTC timestamp and reject naive values."""
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("timestamp must include timezone")
    return parsed.astimezone(timezone.utc)


@dataclass(frozen=True)
class Entitlement:
    """Signed entitlement claims used by the local client."""

    subject: str
    plan: str
    state: EntitlementState
    issued_at: str
    expires_at: str
    grace_until: str
    revision: int
    device_id: str

    def __post_init__(self) -> None:
        """Validate required pseudonymous claims and temporal ordering."""
        if not self.subject or not self.device_id or self.revision < 1:
            raise ValueError("invalid entitlement identity or revision")
        issued = parse_time(self.issued_at)
        expires = parse_time(self.expires_at)
        grace = parse_time(self.grace_until)
        if not issued <= expires <= grace:
            raise ValueError("invalid entitlement time order")

    def to_dict(self) -> dict[str, Any]:
        """Serialize stable token claims."""
        data = asdict(self)
        data["state"] = self.state.value
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Entitlement":
        """Build validated claims from decoded JSON."""
        return cls(**{**data, "state": EntitlementState(data["state"])})
