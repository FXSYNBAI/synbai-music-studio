"""Strict schema for signed stable and beta release manifests."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import json
import re
from typing import Any
from urllib.parse import urlparse

_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_CHANNELS = {"stable", "beta"}


def _version(value: str) -> tuple[int, ...]:
    """Parse a numeric dotted version for deterministic comparisons."""
    try:
        parts = tuple(int(part) for part in value.split("."))
    except ValueError as exc:
        raise ValueError("version must be numeric and dotted") from exc
    if not parts or any(part < 0 for part in parts):
        raise ValueError("invalid version")
    return parts


@dataclass(frozen=True)
class Payload:
    """Describe one immutable release payload."""

    url: str
    size: int
    sha256: str

    def __post_init__(self) -> None:
        """Require HTTPS, positive size and a lowercase SHA-256 digest."""
        if urlparse(self.url).scheme != "https":
            raise ValueError("payload URL must use HTTPS")
        if self.size <= 0 or not _SHA256.fullmatch(self.sha256):
            raise ValueError("invalid payload size or SHA-256")


@dataclass(frozen=True)
class ReleaseManifest:
    """Validated update metadata signed separately with Ed25519."""

    schema_version: int
    app_version: str
    minimum_supported_version: str
    catalog_version: str
    channel: str
    published_at: str
    payload: Payload

    def __post_init__(self) -> None:
        """Reject unknown schema, channel, version or timestamp values."""
        if self.schema_version != 1 or self.channel not in _CHANNELS:
            raise ValueError("unsupported schema or channel")
        _version(self.app_version)
        _version(self.minimum_supported_version)
        datetime.fromisoformat(self.published_at.replace("Z", "+00:00"))

    def supports(self, installed_version: str, channel: str) -> bool:
        """Return whether the client may install this newer release."""
        installed = _version(installed_version)
        return (
            channel == self.channel
            and installed >= _version(self.minimum_supported_version)
            and installed < _version(self.app_version)
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize stable manifest data."""
        return {
            "schema_version": self.schema_version,
            "app_version": self.app_version,
            "minimum_supported_version": self.minimum_supported_version,
            "catalog_version": self.catalog_version,
            "channel": self.channel,
            "published_at": self.published_at,
            "payload": self.payload.__dict__,
        }

    @classmethod
    def from_json(cls, raw: bytes) -> "ReleaseManifest":
        """Decode a strict JSON manifest without accepting unknown fields."""
        data = json.loads(raw)
        expected = {
            "schema_version", "app_version", "minimum_supported_version",
            "catalog_version", "channel", "published_at", "payload",
        }
        if set(data) != expected or set(data["payload"]) != {"url", "size", "sha256"}:
            raise ValueError("unexpected manifest fields")
        return cls(**{**data, "payload": Payload(**data["payload"])})
