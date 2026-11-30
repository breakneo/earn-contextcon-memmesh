"""MemMesh FastAPI 服务：实时桥接 Meko MCP、Postgres/AMP 治理账本与 Web 交互控制台。"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .benchmark import run_benchmark
from .config import MemMeshConfig
from .meko_client import MekoClient
from .orchestrator import run_cross_agent_handoff, seed_project_context
from .pg_ledger import PgLedger
from .rules_engine import summarize_audit
from .self_learning import run_self_learning_loop

cfg = MemMeshConfig.from_env()
app = FastAPI(title="MemMesh Control Plane API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

WEB_DIR = cfg.repo_root / "web"


class AuditRequest(BaseModel):
    code: str = Field(..., min_length=1, max_length=20000)
    required_checks: list[str] = Field(
        default_factory=lambda: ["STD-001", "STD-003", "STD-005", "STD-008", "STD-009", "ADR-001", "ADR-002", "ADR-003"]
    )


class SearchRequest(BaseModel):
    query: str = Field(..., min_length=2, max_length=500)
    agent_id: str = Field(default="opencode-cli", max_length=64)


@app.get("/api/health")
def api_health() -> dict[str, Any]:
    pg = PgLedger(cfg.pg_dsn)
    try:
        pg_info = pg.ping()
    except Exception as exc:
        pg_info = {"ok": False, "error": str(exc)}
    try:
        with MekoClient(cfg.meko_base_url, cfg.meko_token, timeout=10.0) as meko:
            meko_health = meko.health()
            tool_count = len(meko.list_tools())
    except Exception as exc:
        meko_health = {"status": "unreachable", "error": str(exc)}
        tool_count = 0
    return {
        "status": "ok",
        "pg_mode": cfg.pg_mode,
        "postgres": pg_info,
        "meko": meko_health,
        "meko_tool_count": tool_count,
    }


@app.get("/api/overview")
def api_overview() -> dict[str, Any]:
    """返回最新实测数据：优先从 Postgres + Meko 实时聚合，并合并最新快照元信息。"""
    snap_path = WEB_DIR / "snapshot.json"
    snapshot: dict[str, Any] = {}
    if snap_path.is_file():
        snapshot = json.loads(snap_path.read_text(encoding="utf-8"))

    pg = PgLedger(cfg.pg_dsn)
    try:
        pg.init_schema()
        ledger = pg.get_dashboard_summary()
        snapshot["ledger"] = ledger
        snapshot["live_backend"] = True
    except Exception:
        snapshot["live_backend"] = False
    return snapshot


@app.post("/api/search")
def api_search(req: SearchRequest) -> dict[str, Any]:
    """让控制台直接向 Meko Datapack 发起实时 `context_search` 并展示多路召回分值。"""
    try:
        with MekoClient(cfg.meko_base_url, cfg.meko_token, timeout=20.0) as meko:
            conv = meko.create_conversation(title="MemMesh Live Console Search", agent_id=req.agent_id)
            conv_id = conv["id"]
            dp = meko.ensure_datapack(cfg.datapack_name, "MemMesh shared datapack", conv_id)
            res = meko.context_search(
                query=req.query,
                datapack_id=dp["id"],
                conversation_id=conv_id,
                agent_id=req.agent_id,
                limit=6,
            )
            return {
                "query": req.query,
                "agent_id": req.agent_id,
                "latency_ms": res.latency_ms,
                "data": res.data,
            }
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Meko search failed: {exc}") from exc


@app.post("/api/audit")
def api_audit(req: AuditRequest) -> dict[str, Any]:
    """实时静态审计任意候选代码片段是否违反团队 STD/ADR 规范。"""
    return summarize_audit(req.code, req.required_checks)


@app.post("/api/run-demo")
def api_run_demo() -> dict[str, Any]:
    """从控制台一键触发完整的多 Agent 交接 + Self-Learning + 12 任务 Benchmark。"""
    pg = PgLedger(cfg.pg_dsn)
    pg.init_schema()
    with MekoClient(cfg.meko_base_url, cfg.meko_token, timeout=60.0) as meko:
        seed = seed_project_context(cfg, meko, pg)
        handoff = run_cross_agent_handoff(cfg, meko, pg, seed.datapack_id)
        sl = run_self_learning_loop(meko, pg, seed.datapack_id)
        bench = run_benchmark(cfg, meko, pg, seed.datapack_id)
        return {
            "datapack_id": seed.datapack_id,
            "handoff": handoff,
            "self_learning": sl,
            "benchmark": bench,
        }


@app.get("/")
def index() -> FileResponse:
    index_file = WEB_DIR / "index.html"
    if not index_file.is_file():
        raise HTTPException(status_code=404, detail="web/index.html not built yet")
    return FileResponse(index_file)


if WEB_DIR.is_dir():
    app.mount("/static", StaticFiles(directory=str(WEB_DIR)), name="static")
