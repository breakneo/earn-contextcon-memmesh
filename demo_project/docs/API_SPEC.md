# Acme Payments Internal API Contract (v1)

## Standard Headers
- `Idempotency-Key`: Required on all mutating endpoints (UUIDv4 / ULID, TTL 24h).
- `X-Trace-Id`: Propagated across every HTTP, DB, and queue hop.
- `X-Agent-Actor`: Identifies the coding agent or service principal (e.g. `codex-cli`, `opencode-cli`, `memmesh-reviewer`).

## Endpoints
- `POST /v1/payments`: Create payment authorization. Amount MUST be `amount_minor: int`, `currency: str` (ISO-4217 uppercase). EU cards follow ADR-001 (3500ms timeout, `PENDING_3DS_RECONCILE`, max 2 reconcile polls).
- `POST /v1/refunds`: Create partial or full refund. Uses `SELECT ... FOR UPDATE` on parent payment, appends compensating `REFUND` ledger entry, writes `refund.created` into `outbox_events` in same transaction (ADR-002).
- `GET /v1/transactions`: Cursor-paginated ledger list (`cursor`, `limit <= 100`, ordered by `(created_at DESC, id DESC)`, never `OFFSET`, ADR-003).
- `POST /v1/webhooks/psp`: Verifies HMAC-SHA256 with `hmac.compare_digest`, rejects timestamp skew > 300s (`WEBHOOK_TIMESTAMP_EXPIRED`), deduplicates `webhook_event_id` (ADR-004).
- `POST /v1/settlements/fx`: Uses `Decimal` / `rate_micros` with `ROUND_HALF_EVEN` (ADR-005).

## Standard Error Format (STD-010)
```json
{
  "error": {
    "code": "IDEMPOTENCY_PAYLOAD_MISMATCH",
    "message": "Idempotency-Key was previously used with a different request payload.",
    "trace_id": "0194e3f2-..."
  }
}
```
