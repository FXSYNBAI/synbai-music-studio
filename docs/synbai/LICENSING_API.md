# Synbai Licensing API Contract (Draft v1)

Base URL: `https://[LICENSE-WORKER-DOMAIN]/v1`. HTTPS only. JSON responses use
`Cache-Control: no-store`. This contract is not deployed.

## Client endpoints

### `POST /activate`

Request: `{ "activation_code": "...", "device_id": "random-local-id", "app_version": "..." }`.
Response: `{ "token": "ed25519-payload.signature", "server_time": "ISO-8601" }`.
Errors: `400 invalid_request`, `401 invalid_code`, `409 device_limit`, `429 rate_limited`.

### `POST /refresh`

Request: current token plus device ID. Response: revised signed token and server
time. Expired tokens may refresh only while the server entitlement is renewable.

### `POST /deactivate`

Request: current token and device ID. Removes the registration, not local files
or open-source rights. Response: `204`.

### `GET /status`

Authenticated diagnostic returning state, plan, expiry, grace and device count;
never returns Shopify customer details.

## Shopify webhook endpoint

### `POST /webhooks/shopify`

Read the exact raw bytes before JSON parsing. Require
`X-Shopify-Hmac-Sha256`, `X-Shopify-Webhook-Id`, `X-Shopify-Triggered-At`,
topic and shop domain. Verify HMAC first, reject stale delivery timestamps,
reserve the delivery ID transactionally, acknowledge quickly and process via an
idempotent job. Repeated deliveries return `200` without another transition.

The final topic-to-state map depends on the approved Shopify subscription
product/application. It must cover activation/payment, renewal failure,
cancellation, refund and chargeback, and must reconcile against Shopify because
webhook ordering/delivery alone is not authoritative enough.

Official verification reference:
https://shopify.dev/docs/apps/build/webhooks/verify-deliveries

## Token claims

`subject`, `plan`, `state`, `issued_at`, `expires_at`, `grace_until`, `revision`
and `device_id`. The compact token is canonical JSON plus Ed25519 signature.
There is no private key, Shopify secret or customer email in the client.

## Feature access

Opening, exporting and deleting existing local projects never require a server.
New generation requires `active`, `trial` or valid bounded `grace`. The feature
flag `SYNBAI_ENABLE_LICENSING` remains off until live acceptance tests pass.

