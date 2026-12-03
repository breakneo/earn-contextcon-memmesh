#!/usr/bin/env python3
"""在已执行 `meko cloud-link` 后，一键创建 Meko Cloud Datapack + AMP Serverless Postgres 实例并写入 .env.local。

安全说明：
- AMP Serverless Postgres 首次创建的 `cloud_admin_password` 仅返回一次；
- 本脚本自动将其以 0600 权限写入本地 `.env.local`（已被 `.gitignore` 忽略，永不入库、永不在控制台明文打印密码）。
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from memmesh.config import MemMeshConfig
from memmesh.meko_client import MekoClient
from memmesh.pg_ledger import PgLedger


def main() -> None:
    parser = argparse.ArgumentParser(description="Provision Meko Cloud Datapack + AMP Serverless Postgres")
    parser.add_argument("--datapack", default="memmesh-acme-payments-cloud", help="Cloud datapack name")
    parser.add_argument("--cluster-name", default="memmesh-amp-pg", help="AMP cluster name")
    parser.add_argument(
        "--cidr",
        action="append",
        required=True,
        help="Allowed source IP CIDR (repeatable), e.g. 56.10.108.0/24",
    )
    parser.add_argument("--cpu", default=None, help="Optional vCPU (omit for Free Tier 0.5-vCPU default)")
    parser.add_argument("--memory", default=None, help="Optional memory (omit for 4Gi default)")
    args = parser.parse_args()

    cfg = MemMeshConfig.from_env()
    with MekoClient(cfg.meko_base_url, cfg.meko_token, timeout=360.0) as meko:
        tools = set(meko.list_tools())
        if "amp_cluster_create" not in tools:
            print("ERROR: `amp_cluster_create` tool not found. Run `meko cloud-link` first.")
            sys.exit(1)

        conv = meko.create_conversation(title="MemMesh Cloud AMP Provisioning", agent_id="memmesh-infra")
        conv_id = conv.get("id") or conv.get("conversation_id") or ""
        dp = meko.ensure_datapack(
            name=args.datapack,
            description="Cloud shared engineering standards, ADRs, cross-agent memories, and AMP Postgres governance for Acme Payments.",
            conversation_id=conv_id,
        )
        dp_id = dp.get("id") or dp.get("datapack_id") or ""
        print(f"Cloud Datapack ready: {args.datapack} ({dp_id})")

        budget = meko.call_tool("amp_core_budget", {"conversation_id": conv_id, "datapack_id": dp_id}).data
        print("AMP Core Budget:", json.dumps(budget))

        # 检查是否已有同名集群避免重复占用 0.5-vCPU 免费核预算
        existing = meko.call_tool("amp_cluster_list", {"conversation_id": conv_id, "datapack_id": dp_id}).data
        clusters = existing if isinstance(existing, list) else existing.get("clusters", [])
        if any(isinstance(c, dict) and c.get("name") == args.cluster_name for c in clusters):
            print(f"Cluster `{args.cluster_name}` already exists; skipping create to preserve core budget.")
            print("Existing clusters:", json.dumps(clusters, indent=2))
            return

        create_args: dict[str, object] = {
            "name": args.cluster_name,
            "with_writer": True,
            "connectivity_mode": "ingress_external",
            "allowed_cidrs": args.cidr,
            "datapack_id": dp_id,
            "conversation_id": conv_id,
        }
        if args.cpu:
            create_args["cpu"] = args.cpu
        if args.memory:
            create_args["memory"] = args.memory

        print("Creating AMP Serverless Postgres cluster (may take 30–180s)...")
        created = meko.call_tool("amp_cluster_create", create_args).data
        safe_created = {k: ("***REDACTED***" if "password" in k.lower() else v) for k, v in created.items()}
        print("AMP Cluster Created:", json.dumps(safe_created, indent=2))

        if created.get("error"):
            print("AMP creation returned error; aborting.")
            sys.exit(1)

        cluster_id = created.get("cluster_id") or created.get("id") or (created.get("cluster") or {}).get("id")
        default_branch = created.get("default_branch") or created.get("branch") or {}
        branch_id = default_branch.get("branch_id") or default_branch.get("id") or created.get("branch_id")
        password = created.get("cloud_admin_password") or (created.get("writer") or {}).get("cloud_admin_password")
        login_user = created.get("login_user") or (created.get("writer") or {}).get("login_user") or "admin"

        computes = meko.call_tool(
            "amp_compute_list",
            {
                "cluster_id": cluster_id,
                "branch_id": branch_id,
                "datapack_id": dp_id,
                "conversation_id": conv_id,
            },
        ).data
        print("AMP Computes:", json.dumps(computes, indent=2))

        endpoints = (
            computes
            if isinstance(computes, list)
            else computes.get("computes") or computes.get("endpoints") or computes.get("items") or []
        )
        address = ""
        for ep in endpoints:
            if isinstance(ep, dict):
                address = ep.get("address") or ep.get("host") or ep.get("endpoint") or ""
                if address:
                    break

        if not address or not password:
            print("WARNING: Could not extract both address and password automatically. Inspect outputs above.")
            sys.exit(2)

        # 解析 host:port 或纯 host
        host_port = address if ":" in address else f"{address}:5432"
        dsn = f"postgresql://{login_user}:{password}@{host_port}/postgres?sslmode=require"

        # 写入本地 .env.local（0600 权限，永不提交 git）
        env_path = cfg.repo_root / ".env.local"
        env_content = (
            f'MEMMESH_DATAPACK="{args.datapack}"\n'
            f'MEMMESH_PG_MODE="meko-cloud-amp-postgres"\n'
            f'MEMMESH_PG_DSN="{dsn}"\n'
            f'MEMMESH_AMP_CLUSTER_ID="{cluster_id}"\n'
            f'MEMMESH_AMP_BRANCH_ID="{branch_id}"\n'
            f'MEMMESH_AMP_HOST="{host_port}"\n'
        )
        env_path.write_text(env_content, encoding="utf-8")
        os.chmod(env_path, 0o600)
        print(f"Saved credentials securely to {env_path} (mode 0600, gitignored).")

        # 直连 AMP Serverless Postgres 验活并建表（兼容新建端点 DNS 传播 5–45s）
        import time

        pg = PgLedger(dsn)
        last_err: Exception | None = None
        for attempt in range(1, 13):
            try:
                ping_res = pg.ping()
                print("AMP Postgres Ping:", ping_res)
                pg.init_schema()
                print("SUCCESS: All 5 MemMesh governance tables initialized on Meko Cloud AMP Serverless Postgres!")
                last_err = None
                break
            except Exception as exc:
                last_err = exc
                print(f"Waiting for AMP endpoint DNS/readiness (attempt {attempt}/12): {str(exc).splitlines()[0]}")
                time.sleep(5)
        if last_err is not None:
            raise last_err


if __name__ == "__main__":
    main()
