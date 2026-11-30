# Acme Payments Engineering Standards (v2.4)

These mandatory engineering rules apply to **every coding agent** (Claude Code, Codex CLI, OpenCode, Cursor, Kiro) and human contributor working on the Acme Payments Ledger repository.

## 1. Money & Precision
- **STD-001 (No Floating-Point Money)**: Never represent currency amounts with IEEE-754 `float` or JavaScript `number` dollars. Always store and compute amounts as integer minor units (`amount_minor: int`, e.g. cents) paired with ISO-4217 uppercase `currency` (e.g. `"USD"`, `"EUR"`).
- **STD-002 (Explicit Rounding Mode)**: Currency conversion or fee calculation must explicitly specify `ROUND_HALF_EVEN` (banker's rounding) and never rely on implicit float division.

## 2. Idempotency & Distributed Safety
- **STD-003 (Mandatory Idempotency Key)**: Every mutating HTTP endpoint (`POST`, `PUT`, `PATCH`, `DELETE`) under `/v1/payments`, `/v1/refunds`, and `/v1/payouts` MUST require an `Idempotency-Key` header (UUIDv4 or ULID) and check the idempotency ledger before mutating state.
- **STD-004 (Idempotency TTL & Conflict Semantics)**: Idempotency keys expire after `24 hours` (`86400s`). Reusing the same key with a different request payload hash MUST return HTTP `409 Conflict` with error code `IDEMPOTENCY_PAYLOAD_MISMATCH`.
- **STD-005 (Transactional Outbox)**: Never publish Kafka/webhook events directly inside an API handler before DB commit. Always write an event record into `outbox_events` in the same SQL transaction as the ledger write.

## 3. Resilience & External Gateways
- **STD-006 (Bounded Timeout + Jittered Backoff)**: All external issuer/PSP HTTP calls MUST configure an explicit connect+read timeout `<= 4000ms` and exponential backoff with full jitter (`max_retries = 3`). Never retry non-idempotent calls or HTTP `4xx` responses except `429`.
- **STD-007 (Circuit Breaker Isolation)**: Each payment rail (`stripe`, `adyen`, `sepa`, `klarna`) MUST use an isolated circuit breaker keyed by `rail_id` so an outage on one issuer never trips healthy rails.

## 4. Security, Privacy & Observability
- **STD-008 (Zero PII/PAN in Logs)**: Never log raw card PAN, CVV, IBAN, email, or `Authorization` headers. Structured logs MUST pass through `redact_pii()` and emit only `pan_last4` and hashed `customer_ref`.
- **STD-009 (Parameterized SQL Only)**: Dynamic string interpolation (`f"SELECT ... {var}"` or `+`) in SQL queries is strictly forbidden. Always pass bound parameters (`%s` / `$1`).
- **STD-010 (Structured Error Envelope)**: Every API error response MUST return `{ "error": { "code": "<SCREAMING_SNAKE>", "message": "...", "trace_id": "<uuid>" } }` — never leak raw stack traces or SQL errors.
- **STD-011 (Mandatory Trace Context)**: Every service method crossing I/O boundaries MUST propagate `trace_id` and `agent_actor` / `actor_id` into audit logs and OpenTelemetry spans.

## 5. API Contracts & Ledger Invariants
- **STD-012 (Cursor Pagination Only)**: List endpoints (`/v1/transactions`, `/v1/refunds`, `/v1/audit-logs`) MUST use opaque keyset cursor pagination (`cursor`, `limit <= 100`) and NEVER use SQL `OFFSET` pagination.
- **STD-013 (Append-Only Double-Entry Ledger)**: Never `UPDATE` or `DELETE` posted rows in `ledger_entries`. Corrections and refunds MUST be written as compensating reversing entries linked by `parent_entry_id`.
- **STD-014 (UTC ISO-8601 Timestamps)**: All timestamps stored in Postgres and returned over JSON MUST be timezone-aware UTC (`TIMESTAMPTZ` / `YYYY-MM-DDTHH:MM:SSZ`). Never use naive `datetime.now()`.
- **STD-015 (Schema & Migration Backward Compatibility)**: Database migrations MUST follow expand-and-contract (additive columns nullable or defaulted first; never drop or rename a live column in one release).
