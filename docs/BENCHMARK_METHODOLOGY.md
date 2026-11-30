# MemMesh Benchmark Methodology

## 1. Objective
Measure the real, reproducible difference between:
- **Baseline (No Shared Memory)**: Each coding agent starts from a fresh session with static/duplicated project docs + growing cross-session prompt history stuffed into every turn, without shared cross-agent memory.
- **MemMesh (Meko + Postgres)**: Every coding agent queries the shared Meko Datapack via MCP `context_search` and receives only the top-ranked relevant memory & KB slices for the current task.

## 2. Task Suite
12 consecutive ADLC tasks (`T01`–`T12`) across 4 distinct agent identities (`codex-cli`, `opencode-cli`, `memmesh-architect`, `memmesh-reviewer`) on the Acme Payments Ledger domain:
- `T01` EU Card 3DS2 Timeout Handler (`ADR-001`, `STD-001/003/006`)
- `T02` Partial Refund Compensating Ledger (`ADR-002`, `STD-001/003/005/013`)
- `T03` Transactions List Keyset Cursor Pagination (`ADR-003`, `STD-009/012`)
- `T04` PSP Webhook Verifier & Replay Guard (`ADR-004`, `STD-008/010/014`)
- `T05` Multi-Currency Settlement FX & Fee Rounding (`ADR-005`, `STD-001/002/014`)
- `T06` Payout Idempotency Conflict Detection (`STD-003/004/010`)
- `T07` Rail-Isolated Circuit Breaker (`STD-006/007`)
- `T08` Zero-PII Structured Checkout Audit Logger (`STD-008/010`)
- `T09` Cross-Agent Handoff: Klarna Fallback Rule Learned by Agent 1 (`LEARNED-KLARNA`, `STD-005/007`)
- `T10` Audit Log Export Safe SQL & Cursor (`ADR-003`, `STD-009/012/014`)
- `T11` Dispute Reversal Double-Entry Ledger (`ADR-002`, `STD-001/005/013`)
- `T12` PR Review Agent Final Compliance Gate (`STD-003/008/010/014`)

## 3. Scoring & Integrity Guardrails
- **Token Accounting**: Both Baseline and MemMesh use the exact same deterministic estimator (`len(text) / 3.8`), cross-checked against Meko's native `datapack_metrics.context_efficiency.saved_pct` (which independently reported **86%** token savings across live MCP searches).
- **Zero-Subjectivity Quality Gate**: Code compliance is audited deterministically by `src/memmesh/rules_engine.py` (regex + structural checks for every STD/ADR rule). If Meko `context_search` fails to recall the expected domain keywords for a task, the evaluator strictly falls back to Baseline code so recall misses are penalized honestly.
- **Verified Run `BENCH-20261130-144634` (Apple Silicon M4, Meko `1.20261126.1`)**:
  - Input Tokens: `68,087` → `6,973` (`-89.76%`)
  - Violations: `41` → `0` (`-100.0%`)
  - Rework Rounds: `28` → `0` (`-100.0%`)
  - Quality Score: `0.193` → `1.000` (`+0.807`)
  - Recall Hit Rate: `100.0%` (12/12 tasks), average Meko hybrid search latency `311.09 ms`
