# ADR-002: Partial Refund Ledger & Compensating Entries

- **Status**: Accepted (2026-09-28)
- **Owner**: Ledger Team
- **Applies To**: `refund_service`, `ledger_repo`

## Context
Legacy refund code updated `payments.amount_minor` in place, destroying financial auditability and breaking reconciliation when multiple partial refunds occurred concurrently.

## Decision
1. `ledger_entries` is strictly **append-only** (STD-013). Partial and full refunds insert a negative compensating row with `entry_type = 'REFUND'` and `parent_entry_id = original_entry.id`.
2. Concurrency protection MUST acquire a row-level lock (`SELECT ... FOR UPDATE`) on the parent payment row before verifying `sum(refunded_minor) + requested_minor <= captured_minor`.
3. Every refund creation writes a `refund.created` event into `outbox_events` in the **same SQL transaction** (STD-005).
4. Over-refund attempts return HTTP `422 Unprocessable Entity` with error code `REFUND_EXCEEDS_CAPTURED_AMOUNT`.
