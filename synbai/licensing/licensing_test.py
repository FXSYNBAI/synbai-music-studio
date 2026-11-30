"""Unit tests for entitlement states, tokens, webhooks, cache and devices."""

from datetime import datetime, timedelta, timezone
from pathlib import Path
import tempfile
import unittest

from synbai.licensing.client import LicenseClient
from synbai.licensing.device import load_or_create_device_id, reset_device_id
from synbai.licensing.schema import Entitlement
from synbai.licensing.service import MockLicensingService
from synbai.licensing.states import EntitlementState, can_transition
from synbai.licensing.tokens import generate_keypair, verify_entitlement
from synbai.licensing.webhook import shopify_hmac, verify_webhook

NOW = datetime(2026, 11, 30, 12, 0, tzinfo=timezone.utc)


def entitlement(device: str = "dev-1") -> Entitlement:
    """Create deterministic active claims for tests."""
    return Entitlement(
        "acct-hash", "annual", EntitlementState.ACTIVE,
        (NOW - timedelta(days=1)).isoformat(),
        (NOW + timedelta(days=1)).isoformat(),
        (NOW + timedelta(days=4)).isoformat(), 1, device,
    )


class LicensingTests(unittest.TestCase):
    """Exercise security and offline behavior without network or secrets."""

    def test_signed_token_rejects_tampering(self) -> None:
        """Verify good Ed25519 tokens and reject modified payloads."""
        private, public = generate_keypair()
        token = MockLicensingService(private).activate(entitlement())
        self.assertEqual(verify_entitlement(token, public).plan, "annual")
        with self.assertRaises(ValueError):
            verify_entitlement("A" + token[1:], public)

    def test_transitions_and_device_limit_fail_closed(self) -> None:
        """Enforce terminal chargeback and the configured device count."""
        private, _ = generate_keypair()
        service = MockLicensingService(private, max_devices=1)
        service.activate(entitlement())
        with self.assertRaises(PermissionError):
            service.activate(entitlement("dev-2"))
        service.transition("dev-1", EntitlementState.CHARGEBACK)
        self.assertFalse(can_transition(EntitlementState.CHARGEBACK, EntitlementState.ACTIVE))

    def test_webhook_hmac_replay_and_duplicate(self) -> None:
        """Authenticate raw bodies and reject duplicate or stale deliveries."""
        body, secret, seen = b'{"id":1}', b"secret", set()
        headers = {
            "X-Shopify-Hmac-Sha256": shopify_hmac(body, secret),
            "X-Shopify-Webhook-Id": "delivery-1",
            "X-Shopify-Triggered-At": NOW.isoformat(),
        }
        self.assertTrue(verify_webhook(body, headers, secret, seen, NOW))
        self.assertFalse(verify_webhook(body, headers, secret, seen, NOW))
        headers["X-Shopify-Webhook-Id"] = "delivery-2"
        self.assertFalse(verify_webhook(body + b"x", headers, secret, seen, NOW))

    def test_offline_grace_and_clock_rollback(self) -> None:
        """Keep projects accessible while generation obeys grace and clock checks."""
        private, public = generate_keypair()
        token = MockLicensingService(private).activate(entitlement())
        with tempfile.TemporaryDirectory() as folder:
            client = LicenseClient(Path(folder) / "license.json", public)
            client.save(token, NOW)
            self.assertTrue(client.allows("generate", NOW + timedelta(days=2)))
            self.assertFalse(client.allows("generate", NOW + timedelta(days=5)))
            self.assertFalse(client.allows("generate", NOW - timedelta(seconds=1)))
            self.assertTrue(client.allows("open_project", NOW + timedelta(days=99)))

    def test_device_identifier_is_stable_and_resettable(self) -> None:
        """Use a random local identifier instead of a hardware fingerprint."""
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "device.id"
            first = load_or_create_device_id(path)
            self.assertEqual(first, load_or_create_device_id(path))
            self.assertNotEqual(first, reset_device_id(path))


if __name__ == "__main__":
    unittest.main()
