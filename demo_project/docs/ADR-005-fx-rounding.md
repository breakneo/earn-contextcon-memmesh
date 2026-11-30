# ADR-005: Multi-Currency Fee Rounding & Settlement Currency

- **Status**: Accepted (2026-11-04)
- **Owner**: Treasury & FX
- **Applies To**: `fx_service`, `settlement_worker`

## Context
Inconsistent rounding between checkout preview (JS floats) and settlement batch (Python Decimal) produced 1-cent reconciliation drift across 14% of EUR/GBP cross-border orders.

## Decision
1. Represent FX rates as fixed-scale integer micro-units (`rate_micros: int`, 1e6 scale) or `Decimal` quantized strictly with `ROUND_HALF_EVEN` (STD-001, STD-002).
2. Store both `original_amount_minor` / `original_currency` and `settled_amount_minor` / `settled_currency` alongside `fx_rate_micros` on every cross-border ledger entry.
3. Fee calculation formula: `fee_minor = quantize_half_even(amount_minor * fee_bps / 10000) + fixed_fee_minor`.
4. All timestamps in settlement batches MUST be timezone-aware UTC (STD-014).
