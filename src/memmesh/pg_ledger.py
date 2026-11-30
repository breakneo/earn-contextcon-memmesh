"""Postgres / Meko AMP Serverless Postgres 结构化治理账本。

所有 SQL 均严格使用参数化查询（遵守 STD-009），时间字段统一 TIMESTAMPTZ UTC（遵守 STD-014）。
本地开发直连 docker-compose Postgres 16；上云后只需切换 MEMMESH_PG_DSN 至 Meko AMP Serverless Postgres。
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

import psycopg
from psycopg.rows import dict_row


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS adr_registry (
    adr_id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'ACCEPTED',
    applies_to TEXT NOT NULL,
    summary TEXT NOT NULL,
    meko_doc_key TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS agent_handoffs (
    handoff_id TEXT PRIMARY KEY,
    task_id TEXT NOT NULL,
    from_agent TEXT NOT NULL,
    to_agent TEXT NOT NULL,
    datapack_id TEXT NOT NULL,
    conversation_id TEXT NOT NULL,
    memory_id TEXT,
    promoted BOOLEAN NOT NULL DEFAULT FALSE,
    decision_summary TEXT NOT NULL,
    recalled_sources JSONB NOT NULL DEFAULT '[]'::jsonb,
    tokens_sent INTEGER NOT NULL DEFAULT 0,
    tokens_saved INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'COMPLETED',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS rule_violations (
    id BIGSERIAL PRIMARY KEY,
    run_id TEXT NOT NULL,
    mode TEXT NOT NULL,
    task_id TEXT NOT NULL,
    agent_id TEXT NOT NULL,
    rule_id TEXT NOT NULL,
    severity TEXT NOT NULL,
    detail TEXT NOT NULL,
    reworked BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS benchmark_runs (
    run_id TEXT NOT NULL,
    mode TEXT NOT NULL,
    task_id TEXT NOT NULL,
    task_title TEXT NOT NULL,
    agent_id TEXT NOT NULL,
    input_tokens INTEGER NOT NULL,
    output_tokens INTEGER NOT NULL,
    tokens_saved INTEGER NOT NULL DEFAULT 0,
    latency_ms DOUBLE PRECISION NOT NULL,
    violation_count INTEGER NOT NULL,
    rework_rounds INTEGER NOT NULL,
    recalled_hit BOOLEAN NOT NULL DEFAULT FALSE,
    quality_score DOUBLE PRECISION NOT NULL,
    meko_top_score DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    cited_rules JSONB NOT NULL DEFAULT '[]'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (run_id, mode, task_id)
);

CREATE TABLE IF NOT EXISTS self_learning_events (
    event_id TEXT PRIMARY KEY,
    datapack_id TEXT NOT NULL,
    query TEXT NOT NULL,
    gap_reason TEXT NOT NULL,
    score_before DOUBLE PRECISION NOT NULL,
    score_after DOUBLE PRECISION NOT NULL,
    remediation_memory_id TEXT,
    outcome TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
"""


@dataclass
class PgLedger:
    """结构化治理账本访问层（100% PostgreSQL / YugabyteDB YSQL / AMP 兼容）。"""

    dsn: str

    def _connect(self) -> psycopg.Connection[Any]:
        return psycopg.connect(self.dsn, row_factory=dict_row, autocommit=True)

    def init_schema(self) -> None:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(SCHEMA_SQL)

    def ping(self) -> dict[str, Any]:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT version() AS version, NOW() AT TIME ZONE 'UTC' AS utc_now")
                row = cur.fetchone() or {}
                return {
                    "ok": True,
                    "version": str(row.get("version", "")).split(" on ")[0],
                    "utc_now": str(row.get("utc_now", "")),
                }

    def upsert_adr(
        self,
        adr_id: str,
        title: str,
        applies_to: str,
        summary: str,
        meko_doc_key: str | None = None,
        status: str = "ACCEPTED",
    ) -> None:
        sql = """
        INSERT INTO adr_registry (adr_id, title, status, applies_to, summary, meko_doc_key, updated_at)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (adr_id) DO UPDATE SET
            title = EXCLUDED.title,
            status = EXCLUDED.status,
            applies_to = EXCLUDED.applies_to,
            summary = EXCLUDED.summary,
            meko_doc_key = COALESCE(EXCLUDED.meko_doc_key, adr_registry.meko_doc_key),
            updated_at = EXCLUDED.updated_at
        """
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    sql,
                    (
                        adr_id,
                        title,
                        status,
                        applies_to,
                        summary,
                        meko_doc_key,
                        datetime.now(timezone.utc),
                    ),
                )

    def record_handoff(
        self,
        handoff_id: str,
        task_id: str,
        from_agent: str,
        to_agent: str,
        datapack_id: str,
        conversation_id: str,
        decision_summary: str,
        recalled_sources: list[dict[str, Any]],
        tokens_sent: int,
        tokens_saved: int,
        memory_id: str | None = None,
        promoted: bool = False,
        status: str = "COMPLETED",
    ) -> None:
        sql = """
        INSERT INTO agent_handoffs (
            handoff_id, task_id, from_agent, to_agent, datapack_id, conversation_id,
            memory_id, promoted, decision_summary, recalled_sources, tokens_sent, tokens_saved, status
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s, %s, %s)
        ON CONFLICT (handoff_id) DO UPDATE SET
            promoted = EXCLUDED.promoted,
            status = EXCLUDED.status,
            recalled_sources = EXCLUDED.recalled_sources
        """
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    sql,
                    (
                        handoff_id,
                        task_id,
                        from_agent,
                        to_agent,
                        datapack_id,
                        conversation_id,
                        memory_id,
                        promoted,
                        decision_summary,
                        json.dumps(recalled_sources),
                        tokens_sent,
                        tokens_saved,
                        status,
                    ),
                )

    def clear_benchmark_run(self, run_id: str) -> None:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM benchmark_runs WHERE run_id = %s", (run_id,))
                cur.execute("DELETE FROM rule_violations WHERE run_id = %s", (run_id,))

    def record_benchmark_row(
        self,
        run_id: str,
        mode: str,
        task_id: str,
        task_title: str,
        agent_id: str,
        input_tokens: int,
        output_tokens: int,
        tokens_saved: int,
        latency_ms: float,
        violation_count: int,
        rework_rounds: int,
        recalled_hit: bool,
        quality_score: float,
        meko_top_score: float,
        cited_rules: list[str],
    ) -> None:
        sql = """
        INSERT INTO benchmark_runs (
            run_id, mode, task_id, task_title, agent_id, input_tokens, output_tokens,
            tokens_saved, latency_ms, violation_count, rework_rounds, recalled_hit,
            quality_score, meko_top_score, cited_rules
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb)
        ON CONFLICT (run_id, mode, task_id) DO UPDATE SET
            input_tokens = EXCLUDED.input_tokens,
            output_tokens = EXCLUDED.output_tokens,
            tokens_saved = EXCLUDED.tokens_saved,
            latency_ms = EXCLUDED.latency_ms,
            violation_count = EXCLUDED.violation_count,
            rework_rounds = EXCLUDED.rework_rounds,
            recalled_hit = EXCLUDED.recalled_hit,
            quality_score = EXCLUDED.quality_score,
            meko_top_score = EXCLUDED.meko_top_score,
            cited_rules = EXCLUDED.cited_rules
        """
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    sql,
                    (
                        run_id,
                        mode,
                        task_id,
                        task_title,
                        agent_id,
                        input_tokens,
                        output_tokens,
                        tokens_saved,
                        latency_ms,
                        violation_count,
                        rework_rounds,
                        recalled_hit,
                        quality_score,
                        meko_top_score,
                        json.dumps(cited_rules),
                    ),
                )

    def record_violations(
        self,
        run_id: str,
        mode: str,
        task_id: str,
        agent_id: str,
        violations: list[dict[str, Any]],
    ) -> None:
        if not violations:
            return
        sql = """
        INSERT INTO rule_violations (run_id, mode, task_id, agent_id, rule_id, severity, detail)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        """
        with self._connect() as conn:
            with conn.cursor() as cur:
                for v in violations:
                    cur.execute(
                        sql,
                        (
                            run_id,
                            mode,
                            task_id,
                            agent_id,
                            v["rule_id"],
                            v["severity"],
                            v["detail"],
                        ),
                    )

    def record_self_learning(
        self,
        event_id: str,
        datapack_id: str,
        query: str,
        gap_reason: str,
        score_before: float,
        score_after: float,
        remediation_memory_id: str | None,
        outcome: str,
    ) -> None:
        sql = """
        INSERT INTO self_learning_events (
            event_id, datapack_id, query, gap_reason, score_before, score_after,
            remediation_memory_id, outcome
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (event_id) DO UPDATE SET
            score_after = EXCLUDED.score_after,
            remediation_memory_id = EXCLUDED.remediation_memory_id,
            outcome = EXCLUDED.outcome
        """
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    sql,
                    (
                        event_id,
                        datapack_id,
                        query,
                        gap_reason,
                        score_before,
                        score_after,
                        remediation_memory_id,
                        outcome,
                    ),
                )

    def get_dashboard_summary(self) -> dict[str, Any]:
        """聚合 Postgres 治理账本全部关键视图数据，供 Web 控制台和快照导出使用。"""
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT * FROM adr_registry ORDER BY adr_id")
                adrs = [dict(r) for r in cur.fetchall()]

                cur.execute("SELECT * FROM agent_handoffs ORDER BY created_at DESC LIMIT 30")
                handoffs = [dict(r) for r in cur.fetchall()]

                cur.execute(
                    "SELECT * FROM self_learning_events ORDER BY created_at DESC LIMIT 20"
                )
                self_learning = [dict(r) for r in cur.fetchall()]

                cur.execute(
                    """
                    SELECT run_id FROM benchmark_runs
                    ORDER BY created_at DESC LIMIT 1
                    """
                )
                latest = cur.fetchone()
                latest_run_id = latest["run_id"] if latest else None

                bench_rows: list[dict[str, Any]] = []
                violations: list[dict[str, Any]] = []
                if latest_run_id:
                    cur.execute(
                        """
                        SELECT * FROM benchmark_runs
                        WHERE run_id = %s
                        ORDER BY task_id, mode
                        """,
                        (latest_run_id,),
                    )
                    bench_rows = [dict(r) for r in cur.fetchall()]

                    cur.execute(
                        """
                        SELECT * FROM rule_violations
                        WHERE run_id = %s
                        ORDER BY id DESC LIMIT 100
                        """,
                        (latest_run_id,),
                    )
                    violations = [dict(r) for r in cur.fetchall()]

        return {
            "latest_run_id": latest_run_id,
            "adrs": adrs,
            "handoffs": handoffs,
            "self_learning": self_learning,
            "benchmark_rows": bench_rows,
            "violations": violations,
        }
