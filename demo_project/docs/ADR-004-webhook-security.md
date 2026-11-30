# ADR-004: Webhook Signature Verification & Replay Protection

- **Status**: Accepted (2026-10-19)
- **Owner**: Security Engineering
- **Applies To**: `webhook_ingress`, `psp_adapters`

## Context
Unsigned or replayed PSP webhooks could falsely mark unpaid invoices as settled.

## Decision
1. Verify HMAC-SHA256 signatures using constant-time comparison (`hmac.compare_digest`) over `f"{timestamp}.{raw_body}"`.
2. Reject webhooks whose `X-Webhook-Timestamp` skews more than **`300 seconds`** from current UTC time with HTTP `401` (`WEBHOOK_TIMESTAMP_EXPIRED`).
3. Persist seen `webhook_event_id` keys in Postgres with a unique constraint to guarantee idempotent at-most-once processing; duplicate deliveries return HTTP `200` with `{"status": "duplicate_ignored"}`.
4. Never log raw webhook payloads containing customer emails or card metadata without `redact_pii()` (STD-008).
