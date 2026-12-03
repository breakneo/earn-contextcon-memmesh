"""MemMesh CLI 入口：一键初始化、多 Agent 交接、Self-Learning 自愈、12 任务 Benchmark 与控制台服务。"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import typer
import uvicorn
from rich.console import Console
from rich.table import Table

from .benchmark import run_benchmark
from .config import MemMeshConfig
from .meko_client import MekoClient
from .orchestrator import run_cross_agent_handoff, seed_project_context
from .pg_ledger import PgLedger
from .self_learning import run_self_learning_loop

app = typer.Typer(help="MemMesh: One Shared Context Plane for Every Coding Agent (Meko + AMP Postgres)")
console = Console()


def _json_default(obj: Any) -> Any:
    if isinstance(obj, datetime):
        return obj.isoformat()
    return str(obj)


@app.command()
def status() -> None:
    """检查本地/云端 Meko 引擎与 Postgres/AMP 治理账本连接状态。"""
    cfg = MemMeshConfig.from_env()
    with MekoClient(cfg.meko_base_url, cfg.meko_token) as meko:
        health = meko.health()
        tools = meko.list_tools()
        amp = meko.amp_core_budget()
    pg = PgLedger(cfg.pg_dsn)
    pg_ping = pg.ping()

    console.print(f"[bold green]Meko Health:[/bold green] {health} ({len(tools)} MCP tools exposed)")
    console.print(f"[bold cyan]AMP Budget:[/bold cyan] {amp}")
    console.print(f"[bold magenta]Postgres ({cfg.pg_mode}):[/bold magenta] {pg_ping}")


@app.command("run-all")
def run_all(
    export_web_snapshot: bool = typer.Option(
        True, "--export-snapshot/--no-export-snapshot", help="将实测结果同步导出至 web/snapshot.json 供静态 Live Demo 展示"
    ),
) -> None:
    """端到端运行全套实测：Seed -> Cross-Agent Handoff -> Self-Learning -> 12-Task Benchmark。"""
    cfg = MemMeshConfig.from_env()
    pg = PgLedger(cfg.pg_dsn)
    pg.init_schema()

    with MekoClient(cfg.meko_base_url, cfg.meko_token) as meko:
        console.rule("[bold cyan]1/4 Seeding Meko Datapack + Postgres ADR Registry")
        seed = seed_project_context(cfg, meko, pg)
        console.print(
            f"Datapack [bold]{seed.datapack_name}[/bold] ({seed.datapack_id}) ready | "
            f"{len(seed.uploaded_docs)} KB docs uploaded | {seed.adrs_registered} ADRs in Postgres"
        )

        console.rule("[bold cyan]2/4 Cross-Agent Handoff (codex-cli -> memmesh-reviewer -> opencode-cli)")
        handoff = run_cross_agent_handoff(cfg, meko, pg, seed.datapack_id)
        console.print(
            f"Memory={handoff['memory_id']} | Promoted={handoff['promoted']} | "
            f"Recalled={handoff['recalled_count']} items | Agent2 Violations={handoff['agent2_audit']['violation_count']}"
        )

        console.rule("[bold cyan]3/4 Self-Learning Gap Detection & Remediation")
        sl = run_self_learning_loop(meko, pg, seed.datapack_id)
        for ev in sl["events"]:
            console.print(
                f"  {ev['event_id']}: score {ev['score_before']} -> [bold green]{ev['score_after']}[/bold green] "
                f"(delta={ev['delta']:+.4f}, outcome={ev['outcome']})"
            )

        console.rule("[bold cyan]4/4 12-Task ADLC Benchmark (Baseline vs MemMesh)")
        bench = run_benchmark(cfg, meko, pg, seed.datapack_id)
        s = bench["summary"]

        table = Table(title=f"MemMesh Benchmark Summary ({bench['run_id']})")
        table.add_column("Metric", style="cyan")
        table.add_column("Baseline (No Shared Memory)", justify="right", style="red")
        table.add_column("MemMesh (Meko + Postgres)", justify="right", style="green")
        table.add_column("Improvement", justify="right", style="bold yellow")
        table.add_row(
            "Total Input Tokens (12 tasks)",
            f"{s['baseline_total_input_tokens']:,}",
            f"{s['memmesh_total_input_tokens']:,}",
            f"-{s['token_reduction_pct']}%",
        )
        table.add_row(
            "Rule / ADR Violations",
            str(s["baseline_violations"]),
            str(s["memmesh_violations"]),
            f"-{s['violation_reduction_pct']}%",
        )
        table.add_row(
            "Rework Rounds",
            str(s["baseline_rework_rounds"]),
            str(s["memmesh_rework_rounds"]),
            f"-{s['rework_reduction_pct']}%",
        )
        table.add_row(
            "Average Compliance Quality",
            f"{s['baseline_avg_quality']:.3f}",
            f"{s['memmesh_avg_quality']:.3f}",
            f"+{round(s['memmesh_avg_quality'] - s['baseline_avg_quality'], 3):.3f}",
        )
        table.add_row(
            "Cross-Agent Recall Hit Rate",
            "0.0%",
            f"{s['recall_hit_rate_pct']}%",
            f"Avg search {s['avg_meko_search_latency_ms']} ms",
        )
        console.print(table)

        if export_web_snapshot:
            dp_desc = meko.describe_datapack(seed.datapack_id, seed.bootstrap_conversation_id)
            dp_metrics = meko.datapack_metrics(seed.datapack_id, seed.bootstrap_conversation_id)
            amp_budget = meko.amp_core_budget(seed.bootstrap_conversation_id)
            amp_clusters: Any = []
            if "amp_cluster_list" in set(meko.list_tools()):
                try:
                    amp_clusters = meko.call_tool(
                        "amp_cluster_list",
                        {"conversation_id": seed.bootstrap_conversation_id, "datapack_id": seed.datapack_id},
                    ).data
                except Exception:
                    amp_clusters = []
            snapshot = {
                "generated_at": datetime.now(timezone.utc).isoformat(),
                "mode": cfg.pg_mode,
                "meko_cloud": True if "amp_cluster_create" in set(meko.list_tools()) else False,
                "amp_core_budget": amp_budget,
                "amp_clusters": amp_clusters,
                "datapack": dp_desc,
                "datapack_metrics": dp_metrics,
                "handoff": handoff,
                "self_learning": sl,
                "benchmark": bench,
                "ledger": pg.get_dashboard_summary(),
            }
            snap_path = cfg.repo_root / "web" / "snapshot.json"
            snap_path.parent.mkdir(parents=True, exist_ok=True)
            snap_path.write_text(
                json.dumps(snapshot, indent=2, default=_json_default),
                encoding="utf-8",
            )
            console.print(f"[bold green]Exported verified live snapshot to {snap_path}[/bold green]")


@app.command()
def serve(
    host: str = typer.Option("127.0.0.1", help="监听主机地址"),
    port: int = typer.Option(8787, help="监听端口"),
) -> None:
    """启动 MemMesh FastAPI + Web 控制台服务。"""
    uvicorn.run("memmesh.api:app", host=host, port=port, reload=False)


if __name__ == "__main__":
    app()
