"""In-memory entitlement service used for deterministic local integration tests."""

from __future__ import annotations

from dataclasses import replace

from synbai.licensing.schema import Entitlement
from synbai.licensing.states import EntitlementState, can_transition
from synbai.licensing.tokens import sign_entitlement


class MockLicensingService:
    """Model activation, refresh, deactivation and webhook state locally."""

    def __init__(self, private_key: bytes, max_devices: int = 2) -> None:
        """Create an isolated service; production private keys stay in Workers."""
        self.private_key = private_key
        self.max_devices = max_devices
        self.records: dict[str, Entitlement] = {}

    def activate(self, entitlement: Entitlement) -> str:
        """Register a device when the subject has not exceeded its limit."""
        devices = {
            item.device_id for item in self.records.values()
            if item.subject == entitlement.subject
        }
        if entitlement.device_id not in devices and len(devices) >= self.max_devices:
            raise PermissionError("device limit reached")
        self.records[entitlement.device_id] = entitlement
        return sign_entitlement(entitlement, self.private_key)

    def transition(self, device_id: str, target: EntitlementState) -> str:
        """Apply an allowed state transition and issue a revised token."""
        current = self.records[device_id]
        if not can_transition(current.state, target):
            raise ValueError("invalid entitlement transition")
        updated = replace(current, state=target, revision=current.revision + 1)
        self.records[device_id] = updated
        return sign_entitlement(updated, self.private_key)

    def deactivate(self, device_id: str) -> None:
        """Remove a device registration without deleting customer projects."""
        self.records.pop(device_id, None)
