"""Canonical Ed25519 signing for release manifests."""

from __future__ import annotations

import json

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey, Ed25519PublicKey,
)

from synbai.updater.manifest import ReleaseManifest


def canonical_bytes(manifest: ReleaseManifest) -> bytes:
    """Return the only byte representation accepted for signatures."""
    return json.dumps(
        manifest.to_dict(), sort_keys=True, separators=(",", ":")
    ).encode("utf-8")


def sign_manifest(manifest: ReleaseManifest, private_key: bytes) -> bytes:
    """Sign a manifest using a release key stored outside the repository."""
    return Ed25519PrivateKey.from_private_bytes(private_key).sign(
        canonical_bytes(manifest)
    )


def verify_manifest(
    manifest: ReleaseManifest, signature: bytes, public_key: bytes
) -> bool:
    """Verify a release manifest with the public key embedded in the client."""
    try:
        Ed25519PublicKey.from_public_bytes(public_key).verify(
            signature, canonical_bytes(manifest)
        )
        return True
    except (ValueError, InvalidSignature):
        return False
