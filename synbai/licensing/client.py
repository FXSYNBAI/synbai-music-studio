"""Public-key entitlement client with offline grace and rollback protection."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path

from synbai.licensing.states import EntitlementState, permits_generation
from synbai.licensing.tokens import verify_entitlement
from synbai.licensing.schema import parse_time


class LicenseClient:
    """Validate cached tokens without server secrets or network dependency."""

    def __init__(self, cache_path: Path, public_key: bytes) -> None:
        """Configure a local cache and embedded public verification key."""
        self.cache_path = cache_path
        self.public_key = public_key

    def save(self, token: str, checked_at: datetime) -> None:
        """Verify then atomically cache a token and monotonic wall-clock marker."""
        verify_entitlement(token, self.public_key)
        self.cache_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"token": token, "last_seen": checked_at.isoformat()}
        temporary = self.cache_path.with_suffix(self.cache_path.suffix + ".tmp")
        temporary.write_text(json.dumps(payload), encoding="utf-8")
        temporary.replace(self.cache_path)

    def allows(self, operation: str, now: datetime) -> bool:
        """Allow local project access always; gate new generation fail-closed."""
        if operation in {"open_project", "export_existing", "delete_local_data"}:
            return True
        if operation != "generate" or not self.cache_path.exists():
            return False
        try:
            cached = json.loads(self.cache_path.read_text(encoding="utf-8"))
            entitlement = verify_entitlement(cached["token"], self.public_key)
            current = now.astimezone(timezone.utc)
            if current < parse_time(cached["last_seen"]):
                return False
            if current <= parse_time(entitlement.expires_at):
                return permits_generation(entitlement.state)
            return (
                current <= parse_time(entitlement.grace_until)
                and entitlement.state in {EntitlementState.ACTIVE, EntitlementState.GRACE}
            )
        except (ValueError, KeyError, TypeError, json.JSONDecodeError):
            return False
