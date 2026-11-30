"""Ed25519 entitlement signing and public-key-only client verification."""

from __future__ import annotations

import base64
import json

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey, Ed25519PublicKey,
)

from synbai.licensing.schema import Entitlement


def _encode(value: bytes) -> str:
    """Return unpadded URL-safe base64."""
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


def _decode(value: str) -> bytes:
    """Decode unpadded URL-safe base64."""
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def generate_keypair() -> tuple[bytes, bytes]:
    """Generate raw private/public Ed25519 keys for tests or provisioning."""
    private = Ed25519PrivateKey.generate()
    private_raw = private.private_bytes_raw()
    public_raw = private.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw
    )
    return private_raw, public_raw


def sign_entitlement(entitlement: Entitlement, private_key: bytes) -> str:
    """Sign canonical entitlement JSON; private keys belong server-side only."""
    payload = json.dumps(
        entitlement.to_dict(), sort_keys=True, separators=(",", ":")
    ).encode("utf-8")
    signature = Ed25519PrivateKey.from_private_bytes(private_key).sign(payload)
    return f"{_encode(payload)}.{_encode(signature)}"


def verify_entitlement(token: str, public_key: bytes) -> Entitlement:
    """Verify token signature and return validated claims."""
    try:
        payload_text, signature_text = token.split(".", 1)
        payload, signature = _decode(payload_text), _decode(signature_text)
        Ed25519PublicKey.from_public_bytes(public_key).verify(signature, payload)
        return Entitlement.from_dict(json.loads(payload))
    except (ValueError, KeyError, TypeError, json.JSONDecodeError, InvalidSignature) as exc:
        raise ValueError("invalid entitlement token") from exc
