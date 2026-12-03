# ADR-006: US FedNow Instant Transfer Retry & HSM Master Wrapping Key Rotation

- **Status**: Accepted (Self-Learning Remediated)
- **Owner**: Treasury & Security Engineering

## US FedNow Instant Credit Transfer Retry Window and ISO 20022 pacs.002 Rejection Code Handling
1. For US FedNow instant credit transfers, never retry permanent ISO 20022 `pacs.002` rejection codes (`AC03` invalid account, `AM04` insufficient funds).
2. For transient network timeouts, allow at most **1 retry within a 15-second retry window** reusing the original `Idempotency-Key`.
3. Persist every final FedNow settlement disposition into `outbox_events` inside the same Postgres transaction.

## HSM Master Wrapping Key Rotation Cadence and Dual-Key Grace Period for Card Vault Decryption
1. Card vault HSM master wrapping keys rotate every **90 days**.
2. Maintain a **24-hour dual-key active grace period** (`current` + `previous` `key_version`) so all in-flight card authorizations decrypt with zero downtime.
3. Log every key rotation audit event through `redact_pii()` with mandatory `trace_id`.
