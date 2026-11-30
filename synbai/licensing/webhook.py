"""Shopify webhook authentication, replay control, and deduplication."""

from __future__ import annotations

import base64
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
from typing import MutableSet


def shopify_hmac(raw_body: bytes, secret: bytes) -> str:
    """Compute Shopify's base64 HMAC-SHA256 over the unmodified body."""
    digest = hmac.new(secret, raw_body, hashlib.sha256).digest()
    return base64.b64encode(digest).decode("ascii")


def verify_webhook(
    raw_body: bytes,
    headers: dict[str, str],
    secret: bytes,
    processed: MutableSet[str],
    now: datetime,
    max_age: timedelta = timedelta(minutes=5),
) -> bool:
    """Authenticate a fresh, unique webhook and reserve its delivery ID."""
    normalized = {key.lower(): value for key, value in headers.items()}
    supplied = normalized.get("x-shopify-hmac-sha256", "")
    delivery_id = normalized.get("x-shopify-webhook-id", "")
    triggered = normalized.get("x-shopify-triggered-at", "")
    if not supplied or not delivery_id or not triggered:
        return False
    if not hmac.compare_digest(supplied, shopify_hmac(raw_body, secret)):
        return False
    try:
        event_time = datetime.fromisoformat(triggered.replace("Z", "+00:00"))
    except ValueError:
        return False
    if event_time.tzinfo is None:
        return False
    age = now.astimezone(timezone.utc) - event_time.astimezone(timezone.utc)
    if age < timedelta(minutes=-1) or age > max_age or delivery_id in processed:
        return False
    processed.add(delivery_id)
    return True
