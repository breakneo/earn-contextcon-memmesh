# ADR-003: Keyset Cursor Pagination for High-Volume Ledgers

- **Status**: Accepted (2026-10-06)
- **Owner**: Platform Data
- **Applies To**: `transactions_api`, `audit_api`

## Context
`OFFSET 50000` queries on distributed PostgreSQL / YugabyteDB caused full index scans and p99 latencies exceeding 2.8 seconds during merchant month-end exports.

## Decision
1. All list endpoints MUST implement deterministic keyset cursor pagination ordered by `(created_at DESC, id DESC)`.
2. Cursors are Base64URL-encoded JSON tuples `{"created_at": "<iso-utc>", "id": "<uuid>"}`.
3. `limit` defaults to `25` and MUST be clamped strictly to `1 <= limit <= 100`.
4. Response shape MUST include `items`, `next_cursor` (nullable), and `has_more` (boolean).
