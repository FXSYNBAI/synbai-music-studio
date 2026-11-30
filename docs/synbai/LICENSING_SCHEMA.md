# Synbai Licensing Storage Schema (D1 Draft)

The Python implementation is an in-memory reference. The production Worker
should apply equivalent transactional constraints in D1 migrations.

```sql
CREATE TABLE entitlements (
  subject_hash TEXT PRIMARY KEY,
  plan TEXT NOT NULL CHECK (plan IN ('monthly','annual','trial')),
  state TEXT NOT NULL CHECK (state IN
    ('active','trial','grace','expired','cancelled','refunded','chargeback','suspended')),
  expires_at TEXT NOT NULL,
  grace_until TEXT NOT NULL,
  revision INTEGER NOT NULL CHECK (revision > 0),
  source_updated_at TEXT NOT NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

CREATE TABLE devices (
  subject_hash TEXT NOT NULL,
  device_id_hash TEXT NOT NULL,
  activated_at TEXT NOT NULL,
  last_seen_at TEXT NOT NULL,
  deactivated_at TEXT,
  PRIMARY KEY (subject_hash, device_id_hash)
);

CREATE TABLE webhook_deliveries (
  delivery_id TEXT PRIMARY KEY,
  event_id TEXT,
  topic TEXT NOT NULL,
  triggered_at TEXT NOT NULL,
  processed_at TEXT NOT NULL,
  outcome TEXT NOT NULL
);

CREATE TABLE audit_events (
  id TEXT PRIMARY KEY,
  subject_hash TEXT,
  action TEXT NOT NULL,
  outcome TEXT NOT NULL,
  occurred_at TEXT NOT NULL
);
```

Do not store raw activation codes, tokens, customer email, IP address, prompts,
lyrics, audio or hardware identifiers in these tables. Hashes require a
server-side keyed construction and rotation/version strategy, not plain SHA of
guessable identifiers.

Retention periods, deletion behavior, backups and D1 jurisdiction must be
approved in the Privacy Notice before deployment.

