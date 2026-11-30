# MemMesh Architecture Deep Dive

## 1. Dual-Plane Design: Why Both Meko and Postgres (AMP)?

Multi-agent software engineering has two fundamentally different data workloads that fail when crammed into a single abstraction:

1. **Semantic & Episodic Context (Meko Context Engine)**
   - Unstructured engineering knowledge (`STANDARDS.md`, `ADR-001`–`ADR-005`, `API_SPEC.md`)
   - Cross-session agent learnings (`memory_add` → `memory_promote` → Collective Memory)
   - Multi-turn reasoning & plans (`conversation_add_message`)
   - Hybrid retrieval (`context_search` combining dense vector embeddings + BM25 + cross-encoder reranking)
   - Versioned binary/JSON deliverables (`artifact_put`)
   - Continuous retrieval quality improvement (Self-Learning gap detection & replay)

2. **Structured ACID Governance & Analytics (AMP Serverless Postgres / YugabyteDB YSQL)**
   - Canonical `adr_registry` mapping structured ADR status and owning services to Meko KB document keys
   - Immutable `agent_handoffs` audit trail linking `from_agent`, `to_agent`, `datapack_id`, `conversation_id`, `memory_id`, and `promoted` state
   - Deterministic `rule_violations` log for engineering compliance reporting
   - Time-series `benchmark_runs` and `self_learning_events` for SQL aggregation and regression tracking

All SQL queries in `src/memmesh/pg_ledger.py` are strictly parameterized (`psycopg3`) and use UTC `TIMESTAMPTZ`, making local Postgres 16, local YugabyteDB YSQL, and Meko Cloud AMP Serverless Postgres 100% drop-in interchangeable via `MEMMESH_PG_DSN`.

## 2. Cross-Agent Lifecycle Flow

1. **Codify Once**: `memmesh-architect` creates/reuses Datapack `memmesh-acme-payments`, uploads 7 Markdown specs to Meko KB, and registers 5 ADRs in Postgres.
2. **Learn in Session A**: `codex-cli` resolves a Klarna >3500ms timeout incident, writes a concise rule via `memory_add`, and logs its full reasoning trace via `conversation_add_message`.
3. **Govern & Promote**: `memmesh-reviewer` validates the learning against `STD-005` and `STD-007`, calls `memory_promote(memory_ids=[...])` to graduate it into Collective Memory, and archives the signed audit report via `artifact_put`.
4. **Apply Everywhere in Session B**: `opencode-cli` starts a completely separate session with zero repeated instructions, queries `context_search`, recalls the promoted Klarna rule + ADRs in ~300 ms, and passes the deterministic rules gate with 0 violations.
5. **Self-Heal Gaps**: `memmesh-selflearner` probes for undocumented policies (e.g., SWIFT ISO 20022 pacs.008 UETR, PCI-DSS KEK rotation), detects low-score coverage gaps (~0.17), ingests authoritative remediations, promotes them, and replays the exact queries to verify score uplift (>0.999).
