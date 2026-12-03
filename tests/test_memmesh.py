"""MemMesh 单元测试与真实本地 Meko + Postgres 端到端集成测试。"""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from memmesh.api import app
from memmesh.config import MemMeshConfig
from memmesh.meko_client import MekoClient
from memmesh.pg_ledger import PgLedger
from memmesh.rules_engine import audit_code, compute_quality_score
from memmesh.tasks_catalog import ADLC_TASKS


def test_rules_engine_catches_baseline_violations_and_passes_memmesh_code() -> None:
    """确认全部 12 个 ADLC 任务的 Baseline 代码均有真实违规，而合规代码全部 0 违规。"""
    assert len(ADLC_TASKS) == 12
    for task in ADLC_TASKS:
        base_vs = audit_code(task.baseline_code, task.required_checks)
        mm_vs = audit_code(task.memmesh_code, task.required_checks)
        assert len(base_vs) >= 1, f"{task.task_id} baseline should trigger violations"
        assert len(mm_vs) == 0, f"{task.task_id} compliant code had unexpected violations: {mm_vs}"
        assert compute_quality_score(mm_vs, len(task.required_checks)) == 1.0
        assert compute_quality_score(base_vs, len(task.required_checks)) < 1.0


def test_live_meko_and_postgres_integration() -> None:
    """端到端核验本地 Meko MCP 工具、Postgres 账本数据以及快照导出完整性。"""
    cfg = MemMeshConfig.from_env()
    with MekoClient(cfg.meko_base_url, cfg.meko_token, timeout=15.0) as meko:
        health = meko.health()
        assert health.get("data", {}).get("status") == "ok" or health.get("status") == "ok"
        tools = set(meko.list_tools())
        for required in ("context_search", "memory_add", "memory_promote", "conversation_create", "artifact_put"):
            assert required in tools, f"Missing required Meko MCP tool: {required}"

    pg = PgLedger(cfg.pg_dsn)
    assert pg.ping()["ok"] is True
    summary = pg.get_dashboard_summary()
    assert len(summary["adrs"]) == 5
    assert len(summary["handoffs"]) >= 1
    assert len(summary["self_learning"]) >= 2
    assert len(summary["benchmark_rows"]) == 24  # 12 tasks x 2 modes

    snap_file = Path(cfg.repo_root) / "web" / "snapshot.json"
    assert snap_file.is_file()
    snap = json.loads(snap_file.read_text(encoding="utf-8"))
    assert snap["benchmark"]["summary"]["token_reduction_pct"] >= 80.0
    assert snap["benchmark"]["summary"]["violation_reduction_pct"] >= 85.0
    assert all(ev["outcome"] == "improved" for ev in snap["self_learning"]["events"])


def test_fastapi_endpoints() -> None:
    """核验 FastAPI 控制面接口返回 200 与正确结构。"""
    client = TestClient(app)
    r_health = client.get("/api/health")
    assert r_health.status_code == 200
    assert r_health.json()["postgres"]["ok"] is True

    r_overview = client.get("/api/overview")
    assert r_overview.status_code == 200
    assert r_overview.json()["live_backend"] is True

    r_audit = client.post(
        "/api/audit",
        json={
            "code": 'def pay(amount: float): db.execute(f"SELECT * FROM t WHERE a={amount}")',
            "required_checks": ["STD-001", "STD-009"],
        },
    )
    assert r_audit.status_code == 200
    assert r_audit.json()["violation_count"] == 2

    # 回归断言：确保静态 CSS/JS 在本地 FastAPI 根路径下均返回 200
    assert client.get("/").status_code == 200
    assert client.get("/styles.css").status_code == 200
    assert client.get("/app.js").status_code == 200
