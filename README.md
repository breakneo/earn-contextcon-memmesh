# MemMesh — One Shared Context Plane for Every Coding Agent

[![License](https://img.shields.io/badge/license-Apache--2.0-green.svg)](LICENSE)
[![ContextCon](https://img.shields.io/badge/ContextCon-Challenge%2001%20%7C%20Coding%20Agents%20%26%20ADLC-38bdf8.svg)](https://www.hackerearth.com/lp/challenges/contextcon)
[![Powered by Meko](https://img.shields.io/badge/Powered%20by-Meko%20%2B%20AMP%20Postgres-a78bfa.svg)](https://mekodata.ai)

> **Teach the standard once. Every coding agent follows it.**
> Built for **HackerEarth × YugabyteDB — ContextCon: Remember Everything** (Challenge 01: *One Memory, Every Coding Agent*).
> **Live Interactive Control Plane Demo**: https://breakneo.github.io/earn-contextcon-memmesh/
> **Demo Video (2m 26s, 1080p)**: https://youtu.be/mFBb_UqHEQo

Engineering teams now run multiple coding agents side-by-side (**Codex CLI**, **OpenCode**, **Claude Code**, **Cursor**, **Kiro**). Each tool starts from zero every session, static rule files drift, and a production pitfall solved by Agent A is blindly repeated by Agent B an hour later.

**MemMesh** solves coding-agent amnesia with a **Dual-Plane Context Architecture**:
- **Semantic Context Plane (Meko Context Engine over MCP)**: Stores team standards, ADRs, verbatim conversations, decision traces, versioned audit artifacts, and promoted collective memories in a single governed Datapack.
- **Structured Governance Plane (AMP Serverless Postgres / PostgreSQL)**: Persists ACID-consistent `adr_registry`, `agent_handoffs`, `rule_violations`, `benchmark_runs`, and `self_learning_events` tables — zero-code cutover from local Postgres 16 to **Meko Cloud AMP Serverless Postgres** (`amp_cluster_create`).

---

## Verified Benchmark Results (Meko Cloud + AMP Serverless Postgres 18 & Local Meko)

Measured across **12 consecutive ADLC tasks** on the Acme Payments Ledger benchmark (audited deterministically against 15 engineering standards `STD-001`–`STD-015` + 5 ADRs `ADR-001`–`ADR-005` + cross-agent learned rule `LEARNED-KLARNA`):

| Metric | Baseline (No Shared Memory) | MemMesh on **Meko Cloud** (`BENCH-20261203-173008`) | MemMesh on **Local Meko** (`BENCH-20261130-144634`) |
| :--- | :---: | :---: | :---: |
| **Total Input Tokens (12 tasks)** | 68,087 | **5,377 (`-92.10%`)** | **6,973 (`-89.76%`)** |
| **Rule & ADR Violations** | 41 | **4 (`-90.24%`)** | **0 (`-100.0%`)** |
| **Rework Rounds** | 28 | **1 (`-96.43%`)** | **0 (`-100.0%`)** |
| **Avg Compliance Quality Score** | 0.193 | **0.917 (`+0.724`)** | **1.000 (`+0.807`)** |
| **Cross-Agent Recall Hit Rate** | 0.0% | **91.67%** (11/12 tasks) | **100.0%** (12/12 tasks) |
| **Cloud `selflearning_verify`** | `low` (`0.3832` / `0.3222`) | **`high` (`0.8152` / `0.7857`, `improved`)** | `0.17` → `0.999+` (`improved`) |
| **AMP Serverless Postgres** | N/A | **Provisioned PG 18 (`memmesh-amp-pg`, `500m / 4Gi`)** | Local Postgres 16.15 (AMP-compat) |

---

## Full Meko 6-Primitive + AMP Postgres Coverage

| Meko Capability | How MemMesh Uses It |
| :--- | :--- |
| **1. Datapacks** (`datapack_create`, `datapack_describe`, `datapack_metrics`) | Isolated project workspace `memmesh-acme-payments` shared by `codex-cli`, `opencode-cli`, `memmesh-architect`, and `memmesh-reviewer`. |
| **2. Knowledge Base** (`knowledgebase_upload_file` / `knowledgebase_upload_document`) | Indexes 7 authoritative project specs (`STANDARDS.md`, `API_SPEC.md`, `ADR-001`–`ADR-005`) with local/cloud hybrid semantic + BM25 + cross-encoder reranking. |
| **3. Conversations & Decision Traces** (`conversation_create`, `conversation_add_message`) | Captures every agent turn with explicit `reasoning`, `plan`, retrieved sources, and latency/token telemetry. |
| **4. Memory & Collective Promotion** (`memory_add`, `memory_promote`, `context_search`) | Agent 1 (`codex-cli`) captures a Klarna timeout learning → Review Agent (`memmesh-reviewer`) audits and calls `memory_promote` → Agent 2 (`opencode-cli`) recalls it automatically in a brand-new session with 0 violations. |
| **5. Artifacts** (`artifact_put`) | Stores versioned PR compliance review reports (`pr-review-klarna-handoff.json`) and complete 12-task benchmark reports (`benchmark-*.json`) inside the Datapack. |
| **6. Self-Learning Loop** (`selflearning_status` / gap remediation replay) | Detects coverage shortfalls (SWIFT ISO 20022 UETR & PCI-DSS KEK rotation), ingests authoritative policy memories, promotes them, and verifies retrieval scores jumping from `0.17` to `0.999+`. |
| **7. AMP Serverless Postgres** (`amp_cluster_create`, `amp_core_budget`, `amp_compute_list`) | Runs structured governance tables (`adr_registry`, `agent_handoffs`, `rule_violations`, `benchmark_runs`, `self_learning_events`) locally on Postgres 16 and switches to Meko Cloud AMP Serverless Postgres via `scripts/provision_amp_cloud.py`. |

---

## Architecture

```mermaid
flowchart LR
  subgraph Agents["Multi-Coding-Agent Team (One MCP Endpoint)"]
    A1["Codex CLI"]
    A2["OpenCode CLI"]
    A3["Architect Agent"]
    A4["PR Review Agent"]
  end

  subgraph Meko["Semantic Context Plane · Meko Context Engine"]
    DP["Shared Datapack (memmesh-acme-payments)"]
    KB["Knowledge Base (STANDARDS + 5 ADRs)"]
    MEM["Private Memory -> memory_promote -> Collective Memory"]
    TR["Conversations & Decision Traces"]
    ART["Versioned Artifacts"]
    SL["Self-Learning Gap Loop"]
  end

  subgraph PG["Structured Governance Plane · AMP Serverless Postgres"]
    T1["adr_registry"]
    T2["agent_handoffs"]
    T3["rule_violations"]
    T4["benchmark_runs & self_learning_events"]
  end

  UI["MemMesh Control Plane Web UI + Deterministic Rules Auditor"]

  Agents <-->|"MCP /mcp (context_search, memory_add, memory_promote)"| Meko
  Agents -->|"Audit & Telemetry"| UI
  UI <--> Meko
  UI <-->|"Parameterized SQL (psycopg3)"| PG
```

---

## Quickstart (Reproduce Everything in ~2 Minutes)

### Prerequisites
- macOS Apple Silicon (M1–M4, macOS 14+) or Linux (x64/arm64)
- Docker (for local Postgres 16; optional if using Meko Cloud AMP Serverless Postgres)
- Python 3.11+ (`uv` recommended)

### 1. Install & Start Local Meko
```bash
curl -fsSL https://mekodata.ai/install.sh | sh -s -- --non-interactive --no-service
# Note (macOS symlink tip): if `meko start` reports context_engine missing under ~/.local/context_engine,
# point ~/.meko/config.toml to ~/.local/share/meko/app/current/context_engine and restart.
meko start
meko status
```

### 2. Connect Multiple Coding Agents to the Same Meko Datapack
```bash
meko agent list
meko agent connect codex
meko agent connect opencode
# Also supported: claude, cursor, kiro
```

### 3. Run MemMesh End-to-End Pipeline & 12-Task Benchmark
```bash
docker compose up -d
uv venv && source .venv/bin/activate
uv pip install -e ".[dev]"

# Verify Meko + Postgres connectivity
memmesh status

# Run full E2E: Seed KB & ADRs -> Cross-Agent Handoff -> Self-Learning -> 12-Task Benchmark
memmesh run-all

# Run automated unit + live integration test suite
pytest -v

# Start interactive control plane at http://127.0.0.1:8787
memmesh serve
```

### 4. Cut Over to Meko Cloud + AMP Serverless Postgres (Optional, Free Tier)
```bash
meko cloud-link
python scripts/provision_amp_cloud.py --cidr "$(curl -s https://ifconfig.me)/32"
export MEMMESH_PG_MODE="meko-cloud-amp-postgres"
export MEMMESH_PG_DSN="postgresql://admin:<PASSWORD>@<AMP_ENDPOINT>:5432/postgres?sslmode=require"
memmesh run-all
```

---

## Project Layout

- `src/memmesh/meko_client.py` — Streamable HTTP MCP JSON-RPC 2.0 & REST client for local Meko & Meko Cloud
- `src/memmesh/pg_ledger.py` — Parameterized PostgreSQL / AMP Serverless Postgres governance ledger
- `src/memmesh/rules_engine.py` — Deterministic static auditor enforcing `STD-001`–`STD-015`, `ADR-001`–`ADR-005`, and team-learned rules
- `src/memmesh/orchestrator.py` — Multi-agent handoff workflow (`codex-cli` → `memmesh-reviewer` `memory_promote` → `opencode-cli`)
- `src/memmesh/self_learning.py` — Automated context gap detection, remediation, promotion, and replay verification
- `src/memmesh/benchmark.py` — 12-task Baseline vs MemMesh A/B benchmark engine + Artifact archival
- `web/` — Zero-build interactive Control Plane UI (works live against FastAPI or standalone on GitHub Pages via `web/snapshot.json`)
- `docs/ARCHITECTURE.md` & `docs/BENCHMARK_METHODOLOGY.md` — Deep-dive architecture and measurement methodology
