# ADR-001: EU PSD2 3DS2 Timeout & Safe Retry Policy

- **Status**: Accepted (2026-09-14)
- **Owner**: Payments Core Architecture
- **Applies To**: `checkout`, `card_gateway`, `webhook_processor`

## Context
During Q3 2026, EU card issuers frequently experienced 3DS2 challenge verification latency spikes (3.5s–6.2s). Naive retries triggered duplicate authorizations and customer double charges.

## Decision
1. Set issuer authorization timeout to **`3500ms`** (within STD-006 ceiling of 4000ms) for 3DS2 verification calls.
2. When an EU card (`region == "EU"`) hits a 3DS2 timeout, **DO NOT immediately retry authorization**. Instead transition the payment to `PENDING_3DS_RECONCILE` and enqueue a reconciliation poll with the original `Idempotency-Key` after `1500ms` jittered backoff.
3. Maximum automatic reconciliation attempts: **`2`**. On exhaustion, fail with structured error code `EU_3DS_ISSUER_TIMEOUT` and trigger fallback notification without creating a second charge.

## Consequences
Duplicate EU card charges dropped from 1.8% to 0.00% while keeping checkout p95 latency under 4.1s.
