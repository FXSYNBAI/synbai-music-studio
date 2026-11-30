# Synbai Subscription State Machine

## States

`trial`, `active`, `grace`, `expired`, `cancelled`, `refunded`, `chargeback`
and `suspended`. Only `trial`, `active` and time-valid `grace` permit new local
generation. Existing projects remain accessible in every state.

## Principal transitions

```text
trial -> active | expired
active -> grace | expired | cancelled | refunded | chargeback | suspended
grace -> active | expired | cancelled | suspended
suspended -> active | expired | cancelled
expired -> active
cancelled -> active
refunded -> terminal
chargeback -> terminal
```

Same-state events are idempotent. Every accepted change increments `revision`.
Older source timestamps or lower revisions cannot overwrite newer state.
Refund and chargeback are terminal in the automated path; reinstatement requires
an explicit audited support decision rather than a webhook race.

## Offline behavior

- Before `expires_at`: signed `active` or `trial` permits generation.
- After expiry and before `grace_until`: a previously active entitlement may
  permit generation in bounded grace.
- After `grace_until`, invalid signature, missing cache or clock rollback:
  generation fails closed.
- Opening/exporting/deleting local projects always remains available.

## Event ordering

Shopify does not guarantee webhook order. Store delivery ID for deduplication,
event ID for correlation, and source timestamp/revision for last-write rules.
Run periodic reconciliation; never derive canonical subscription state solely
from arrival order.

