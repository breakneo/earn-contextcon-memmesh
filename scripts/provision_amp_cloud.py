#!/usr/bin/env python3
"""在已执行 `meko cloud-link` 后，一键通过 Meko MCP 创建 AMP Serverless Postgres 实例并初始化 MemMesh 表结构。

用法:
  1. 先运行 `meko cloud-link` 登录 Meko Cloud（免绑卡免费版）
  2. 执行 `python scripts/provision_amp_cloud.py --cidr "$(curl -s https://ifconfig.me)/32"`
  3. 按输出提示导出 MEMMESH_PG_DSN 即可零代码改动切到 Meko AMP Serverless Postgres
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from memmesh.config import MemMeshConfig
from memmesh.meko_client import MekoClient
from memmesh.pg_ledger import PgLedger


def main() -> None:
    parser = argparse.ArgumentParser(description="Provision Meko AMP Serverless Postgres for MemMesh")
    parser.add_argument("--cluster-name", default="memmesh-governance-pg", help="AMP cluster name")
    parser.add_argument("--cidr", required=True, help="Allowed source IP CIDR, e.g. 203.0.113.10/32")
    parser.add_argument("--cpu", default="1", help="vCPU budget (check amp_core_budget first)")
    parser.add_argument("--memory", default="1Gi", help="Memory size with unit, e.g. 1Gi")
    args = parser.parse_args()

    cfg = MemMeshConfig.from_env()
    with MekoClient(cfg.meko_base_url, cfg.meko_token, timeout=360.0) as meko:
        tools = set(meko.list_tools())
        if "amp_cluster_create" not in tools:
            print("ERROR: `amp_cluster_create` tool not found. Run `meko cloud-link` first to link Meko Cloud.")
            sys.exit(1)

        budget = meko.call_tool("amp_core_budget", {}).data
        print("AMP Core Budget:", budget)

        conv = meko.create_conversation(title="MemMesh AMP Provisioning", agent_id="memmesh-infra")
        conv_id = conv["id"]
        dp = meko.ensure_datapack(cfg.datapack_name, "MemMesh shared datapack", conv_id)
        dp_id = dp["id"]

        created = meko.call_tool(
            "amp_cluster_create",
            {
                "name": args.cluster_name,
                "with_writer": True,
                "cpu": args.cpu,
                "memory": args.memory,
                "connectivity_mode": "ingress_external",
                "allowed_cidrs": [args.cidr],
                "datapack_id": dp_id,
                "conversation_id": conv_id,
            },
        ).data
        print("AMP Cluster Created:", {k: v for k, v in created.items() if "password" not in k.lower()})

        cluster_id = created.get("cluster_id") or created.get("id")
        branch_id = (created.get("default_branch") or {}).get("branch_id") or created.get("branch_id")
        password = created.get("cloud_admin_password")
        computes = meko.call_tool(
            "amp_compute_list",
            {"cluster_id": cluster_id, "branch_id": branch_id},
        ).data

        endpoints = computes if isinstance(computes, list) else computes.get("computes", computes.get("endpoints", []))
        address = endpoints[0].get("address") if endpoints and isinstance(endpoints[0], dict) else ""
        if address and password:
            dsn = f"postgresql://admin:{password}@{address}:5432/postgres?sslmode=require"
            print("\n=== Initializing MemMesh Schema on AMP Serverless Postgres ===")
            PgLedger(dsn).init_schema()
            print("Schema initialized successfully on AMP Serverless Postgres!")
            print("Save this password securely (shown once) and export:")
            print(f'  export MEMMESH_PG_MODE="meko-cloud-amp-postgres"')
            print(f'  export MEMMESH_PG_DSN="postgresql://admin:<PASSWORD>@{address}:5432/postgres?sslmode=require"')
        else:
            print("Cluster provisioned; inspect `amp_compute_list` output:", computes)


if __name__ == "__main__":
    main()
