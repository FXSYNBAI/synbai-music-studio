# Synbai Licensing - Threat Model (Etapa 8)

Status: local design and reference implementation; no live deployment.

## Assets and trust boundaries

Assets are subscription entitlements, Worker signing key, Shopify client secret,
customer-to-entitlement mapping and device registrations. The Windows client is
untrusted and contains only an Ed25519 public key. Shopify and the Worker cross
an authenticated webhook boundary. D1 is server-side authority. Projects,
prompts, lyrics and audio remain outside licensing data.

## Threats and controls

| Threat | Control | Residual risk |
|---|---|---|
| Forged entitlement | Ed25519 signature; private key only in Worker secret | Patched clients can bypass local checks; server-only premium services must recheck. |
| Webhook forgery | HMAC-SHA256 over raw body; constant-time comparison | Secret compromise requires rotation and reconciliation. |
| Duplicate/replayed webhook | Persistent `X-Shopify-Webhook-Id`; triggered-at window; idempotent update | Shopify ordering is not guaranteed; revision/timestamp reconciliation required. |
| Stolen token | Device-scoped, short expiry, configurable device limit | Device identifiers are not strong device attestation. |
| Clock rollback | Cache last verified wall clock and fail closed for generation | Offline users with broken clocks need a recovery flow. |
| Database or log PII leakage | Pseudonymous subject; minimal audit fields; no prompts/audio | Shopify still holds canonical customer data. |
| Brute-force activation | Rate limit by account/device/IP; generic errors | Cloudflare regional bindings are approximate, not strict global limits. |
| Key leakage | Worker secrets; no key in Git/D1/client/logs; rotation plan | Operational access remains a risk. |
| Worker outage | Signed offline cache and bounded grace | New activations and refreshes remain unavailable. |
| Malicious refund/chargeback race | Terminal states, monotonic revisions, reconciliation job | Incorrect Shopify mapping can revoke valid users. |

## Privacy and deletion

Store only pseudonymous account ID, plan, entitlement state, timestamps,
revision and random resettable device ID. Do not store prompts, lyrics, audio,
hardware serials or a fingerprint. Deactivation removes the device registration;
account deletion requires a separately authenticated server workflow and Shopify
retention review.

## Security gates before live use

- Independent review of Worker, D1 migrations and key rotation.
- Abuse/rate-limit tests and webhook reconciliation job.
- Secret scanning, staging environment and incident runbook.
- Verify Shopify topics and payload mappings against the selected commercial
  subscription application before creating products.

