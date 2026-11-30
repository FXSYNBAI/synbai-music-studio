# Etapa 8 - Local Licensing Implementation

## Implemented

- Eight-state fail-closed subscription machine.
- Ed25519 token signing and public-key-only client verification.
- Shopify raw-body HMAC verification, replay window and delivery deduplication.
- Atomic local token cache, bounded offline grace and clock rollback check.
- Random resettable device ID without hardware fingerprinting.
- Configurable device limit and local activation/transition/deactivation mock.
- Licensing feature flag off by default.

## Not implemented or deployed

- No Shopify products, selling plans, app or live webhook subscriptions.
- No Cloudflare Worker, D1 database, Pages/R2 change or secret provisioning.
- No real customer identity mapping, email delivery or production rate limiter.
- No production private key. Test keys are ephemeral.

## Costs and failure points

Cloudflare and Shopify pricing/limits change and must be recorded when accounts
and traffic estimates are known. D1 operations, Workers requests, Durable
Objects (if strict global rate limiting is required), R2 delivery, Shopify plan
fees, taxes and payment processing are recurring-cost inputs.

Failure points include webhook delay/loss/order, D1 outage, secret/key rotation,
clock errors, device-limit support cases, refunds/chargebacks, Shopify API
version changes and Worker/domain outage. Signed offline grace reduces outage
impact but deliberately does not make the system impossible to bypass.

## Next live gate

Select the exact Shopify subscription mechanism and products, confirm device
limit/grace/trial policy, create a staging Worker/D1 with secrets, port the
reference rules, run webhook fixtures and reconciliation tests, and complete a
privacy/security review. Those actions require owner authorization and account
access.

Official references:

- Shopify webhook verification: https://shopify.dev/docs/apps/build/webhooks/verify-deliveries
- Shopify webhook structure: https://shopify.dev/docs/api/webhooks/latest
- Cloudflare rate limiting: https://developers.cloudflare.com/workers/runtime-apis/bindings/rate-limit/
- Cloudflare D1: https://developers.cloudflare.com/d1/
- Cloudflare secrets: https://developers.cloudflare.com/workers/configuration/secrets/
