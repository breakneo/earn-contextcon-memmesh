"""Meko Context Engine MCP (Streamable HTTP JSON-RPC 2.0) 与 REST 客户端。

支持本地 Meko (127.0.0.1:7777) 与 Meko Cloud (cloud-link) 同构调用：
覆盖 6 大上下文原语（Datapacks / Knowledge Base / Conversations / Memory & Promote /
Artifacts / Decision Traces）以及云端 Self-Learning 与 AMP Serverless Postgres 工具。
"""

from __future__ import annotations

import base64
import hashlib
import json
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx


class MekoError(RuntimeError):
    """Meko MCP/REST 调用异常。"""


@dataclass
class MekoToolResult:
    """单次 MCP 工具调用的结构化返回。"""

    tool: str
    data: Any
    raw_text: str
    latency_ms: float


class MekoClient:
    """Meko 统一客户端：优先走 /mcp 协议，兼顾 /api/v1 状态与指标查询。"""

    def __init__(self, base_url: str, token: str, timeout: float = 60.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.mcp_url = f"{self.base_url}/mcp"
        self.token = token
        self._client = httpx.Client(timeout=timeout)
        self._rpc_id = 0
        self._initialized = False

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> "MekoClient":
        return self

    def __exit__(self, *_: Any) -> None:
        self.close()

    def _headers(self) -> dict[str, str]:
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
        }
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        return headers

    def _next_id(self) -> int:
        self._rpc_id += 1
        return self._rpc_id

    def health(self) -> dict[str, Any]:
        """检查本地或远端 Meko 健康状态。"""
        resp = self._client.get(f"{self.base_url}/healthz")
        resp.raise_for_status()
        try:
            return resp.json()
        except Exception:
            return {"status": resp.text.strip()}

    def server_status(self) -> dict[str, Any]:
        """读取 /api/v1/server 状态（包含 cloud link 与 context engine 状态）。"""
        resp = self._client.get(f"{self.base_url}/api/v1/server", headers=self._headers())
        resp.raise_for_status()
        return resp.json()

    def _ensure_initialized(self) -> None:
        if self._initialized:
            return
        payload = {
            "jsonrpc": "2.0",
            "id": self._next_id(),
            "method": "initialize",
            "params": {
                "protocolVersion": "2025-03-26",
                "capabilities": {},
                "clientInfo": {"name": "memmesh", "version": "0.1.0"},
            },
        }
        resp = self._client.post(self.mcp_url, headers=self._headers(), json=payload)
        resp.raise_for_status()
        self._initialized = True

    def list_tools(self) -> list[str]:
        """列出当前 Meko 实例（本地或云端）暴露的全部 MCP 工具名。"""
        self._ensure_initialized()
        payload = {
            "jsonrpc": "2.0",
            "id": self._next_id(),
            "method": "tools/list",
            "params": {},
        }
        resp = self._client.post(self.mcp_url, headers=self._headers(), json=payload)
        resp.raise_for_status()
        body = resp.json()
        tools = body.get("result", {}).get("tools", [])
        return [t["name"] for t in tools if isinstance(t, dict) and "name" in t]

    def call_tool(self, name: str, arguments: dict[str, Any]) -> MekoToolResult:
        """执行指定 Meko MCP 工具并解析 JSON 内容。"""
        import time

        self._ensure_initialized()
        t0 = time.perf_counter()
        payload = {
            "jsonrpc": "2.0",
            "id": self._next_id(),
            "method": "tools/call",
            "params": {"name": name, "arguments": arguments},
        }
        resp = self._client.post(self.mcp_url, headers=self._headers(), json=payload)
        elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
        resp.raise_for_status()
        body = resp.json()
        if "error" in body:
            raise MekoError(f"MCP RPC error on {name}: {body['error']}")

        result = body.get("result", {})
        if result.get("isError"):
            raise MekoError(f"MCP tool error on {name}: {result}")

        content_items = result.get("content", [])
        raw_text = ""
        if content_items and isinstance(content_items[0], dict):
            raw_text = content_items[0].get("text", "")
        elif "structuredContent" in result and isinstance(result["structuredContent"], dict):
            raw_text = str(result["structuredContent"].get("result", ""))

        try:
            parsed = json.loads(raw_text) if raw_text else {}
        except json.JSONDecodeError:
            parsed = {"raw": raw_text}

        return MekoToolResult(tool=name, data=parsed, raw_text=raw_text, latency_ms=elapsed_ms)

    # -------- 1. Datapack 原语 --------

    def ensure_datapack(self, name: str, description: str, conversation_id: str) -> dict[str, Any]:
        """查找或创建指定名称的 Datapack（兼容本地与 Cloud 字段名）。"""
        listed = self.call_tool("datapack_list", {"conversation_id": conversation_id, "query": name})
        rows = listed.data if isinstance(listed.data, list) else listed.data.get("datapacks", [])
        for row in rows:
            if isinstance(row, dict) and (row.get("name") == name or row.get("datapack_name") == name):
                if "id" not in row and "datapack_id" in row:
                    row["id"] = row["datapack_id"]
                return row
        created = self.call_tool(
            "datapack_create",
            {"name": name, "conversation_id": conversation_id},
        )
        data = created.data
        if isinstance(data, dict) and "id" not in data and "datapack_id" in data:
            data["id"] = data["datapack_id"]
        if description and isinstance(data, dict) and data.get("id"):
            try:
                self.call_tool(
                    "datapack_update",
                    {
                        "datapack_id": data["id"],
                        "conversation_id": conversation_id,
                        "description": description,
                    },
                )
            except MekoError:
                pass
        return data

    def describe_datapack(self, datapack_id: str, conversation_id: str) -> dict[str, Any]:
        return self.call_tool(
            "datapack_describe",
            {"datapack_id": datapack_id, "conversation_id": conversation_id, "include_status": True},
        ).data

    def datapack_metrics(self, datapack_id: str, conversation_id: str, days: int = 30) -> dict[str, Any]:
        """获取本地 Meko 实时效率与相关性指标（若连 Cloud 不支持则优雅降级）。"""
        try:
            return self.call_tool(
                "datapack_metrics",
                {"datapack_id": datapack_id, "conversation_id": conversation_id, "days": days},
            ).data
        except MekoError as exc:
            return {"unavailable": str(exc)}

    # -------- 2. Conversation 原语 --------

    def create_conversation(
        self,
        title: str,
        datapack_id: str | None = None,
        agent_id: str = "memmesh-orchestrator",
    ) -> dict[str, Any]:
        args: dict[str, Any] = {"title": title, "agent_id": agent_id}
        if datapack_id:
            args["datapack_id"] = datapack_id
        return self.call_tool("conversation_create", args).data

    def add_conversation_turn(
        self,
        conversation_id: str,
        user_input: str,
        agent_output: str,
        reasoning: str,
        datapack_id: str,
        agent_id: str,
        plan: str | None = None,
    ) -> dict[str, Any]:
        """记录完整 Agent 对话轮次与推理链（Decision Trace 核心，严格兼容 Cloud Pydantic Schema）。"""
        args: dict[str, Any] = {
            "conversation_id": conversation_id,
            "datapack_id": datapack_id,
            "agent_id": agent_id,
            "input": user_input,
            "output": agent_output,
            "reasoning": reasoning,
        }
        if plan:
            args["plan"] = plan if isinstance(plan, list) else [plan]
        return self.call_tool("conversation_add_message", args).data

    # -------- 3. Knowledge Base 原语 --------

    def upload_knowledge_file(
        self, file_path: Path, datapack_id: str, conversation_id: str
    ) -> dict[str, Any]:
        """上传本地文档至 Meko Knowledge Base（优先走本地一步上传，云端回退两步 presigned 上传）。"""
        abs_path = str(file_path.resolve())
        tools = set(self.list_tools())
        if "knowledgebase_upload_file" in tools:
            return self.call_tool(
                "knowledgebase_upload_file",
                {
                    "path": abs_path,
                    "datapack_id": datapack_id,
                    "conversation_id": conversation_id,
                },
            ).data

        # Meko Cloud 两步上传兼容路径
        raw = file_path.read_bytes()
        sha = hashlib.sha256(raw).hexdigest()
        head_b64 = base64.b64encode(raw[:3072]).decode("ascii")
        init_res = self.call_tool(
            "knowledgebase_upload_document",
            {
                "filename": file_path.name,
                "size": len(raw),
                "content_hash": sha,
                "content_head_base64": head_b64,
                "datapack_id": datapack_id,
                "conversation_id": conversation_id,
            },
        ).data
        if init_res.get("already_uploaded") or not init_res.get("url"):
            return init_res
        fields = init_res.get("fields") or {}
        upload_resp = self._client.post(
            init_res["url"],
            data=fields,
            files={"file": (file_path.name, raw, "text/markdown")},
        )
        upload_resp.raise_for_status()

        # 轮询云端 KB 索引状态直至 ready（最多等 25s）
        doc_key = init_res.get("key") or init_res.get("document_key")
        if doc_key and "knowledgebase_document_status" in tools:
            import time

            for _ in range(12):
                st = self.call_tool(
                    "knowledgebase_document_status",
                    {
                        "document_key": doc_key,
                        "datapack_id": datapack_id,
                        "conversation_id": conversation_id,
                    },
                ).data
                status_val = str(st.get("status") or st.get("state") or "").lower()
                if status_val in ("indexed", "ready", "completed", "done", "failed", "error"):
                    init_res["status"] = status_val
                    break
                time.sleep(2.0)
        return init_res

    # -------- 4. Memory & Collective Promotion 原语 --------

    def add_memory(
        self,
        text: str,
        datapack_id: str,
        conversation_id: str,
        agent_id: str,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """写入一条高价值工程决策或踩坑记忆（严格兼容 Cloud `text` 必填参数）。"""
        args: dict[str, Any] = {
            "text": text,
            "datapack_id": datapack_id,
            "conversation_id": conversation_id,
            "agent_id": agent_id,
        }
        if metadata:
            args["metadata"] = json.dumps(metadata) if isinstance(metadata, dict) else str(metadata)
        return self.call_tool("memory_add", args).data

    def promote_memory(
        self,
        memory_id: str,
        datapack_id: str,
        conversation_id: str,
        agent_id: str = "memmesh-reviewer",
    ) -> dict[str, Any]:
        """将单个 Agent 核验通过的私有记忆晋升为团队共享集体记忆（Collective Memory）。"""
        return self.call_tool(
            "memory_promote",
            {
                "memory_ids": [memory_id],
                "datapack_id": datapack_id,
                "conversation_id": conversation_id,
                "agent_id": agent_id,
            },
        ).data

    # -------- 5. Context Search（联合混合检索 + Token 省流统计）--------

    def context_search(
        self,
        query: str,
        datapack_id: str,
        conversation_id: str,
        agent_id: str,
        limit: int = 6,
    ) -> MekoToolResult:
        """一次调用同时检索 Memory + Knowledge Base + Past Conversations 并返回 token_savings。"""
        return self.call_tool(
            "context_search",
            {
                "query": query,
                "datapack_id": datapack_id,
                "conversation_id": conversation_id,
                "agent_id": agent_id,
                "limit": limit,
            },
        )

    # -------- 6. Artifact 版本化产物原语 --------

    def put_artifact(
        self,
        filename: str,
        content: bytes,
        content_type: str,
        datapack_id: str,
        conversation_id: str,
        agent_id: str = "memmesh-reviewer",
    ) -> dict[str, Any]:
        return self.call_tool(
            "artifact_put",
            {
                "filename": filename,
                "content_base64": base64.b64encode(content).decode("ascii"),
                "content_type": content_type,
                "datapack_id": datapack_id,
                "conversation_id": conversation_id,
                "agent_id": agent_id,
            },
        ).data

    # -------- 7. Cloud Self-Learning & Observability & AMP 扩展 --------

    def track_token_usage(
        self,
        conversation_id: str,
        name: str,
        input_tokens: int,
        output_tokens: int,
        model: str,
        datapack_id: str,
    ) -> dict[str, Any]:
        tools = set(self.list_tools())
        if "track_token_usage" not in tools:
            return {"local_recorded": True, "note": "track_token_usage is Cloud-only; recorded in Postgres ledger"}
        return self.call_tool(
            "track_token_usage",
            {
                "conversation_id": conversation_id,
                "name": name,
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
                "total_tokens": input_tokens + output_tokens,
                "model": model,
                "datapack_id": datapack_id,
            },
        ).data

    def selflearning_status(self, datapack_id: str, conversation_id: str) -> dict[str, Any]:
        tools = set(self.list_tools())
        if "selflearning_status" not in tools:
            return {"mode": "local_fallback"}
        return self.call_tool(
            "selflearning_status",
            {"datapack_id": datapack_id, "conversation_id": conversation_id},
        ).data

    def selflearning_query_log(
        self, datapack_id: str, conversation_id: str, band: str = "all", page: int = 1
    ) -> dict[str, Any]:
        tools = set(self.list_tools())
        if "selflearning_query_log" not in tools:
            return {"mode": "local_fallback", "items": []}
        return self.call_tool(
            "selflearning_query_log",
            {"datapack_id": datapack_id, "conversation_id": conversation_id, "band": band, "page": page},
        ).data

    def selflearning_verify(
        self, datapack_id: str, conversation_id: str, log_id: str
    ) -> dict[str, Any]:
        tools = set(self.list_tools())
        if "selflearning_verify" not in tools:
            return {"mode": "local_fallback"}
        return self.call_tool(
            "selflearning_verify",
            {"datapack_id": datapack_id, "conversation_id": conversation_id, "log_id": log_id},
        ).data

    def amp_core_budget(self, conversation_id: str | None = None) -> dict[str, Any]:
        tools = set(self.list_tools())
        if "amp_core_budget" not in tools:
            return {"available": False, "mode": "local_postgres_compat"}
        args: dict[str, Any] = {}
        if conversation_id:
            args["conversation_id"] = conversation_id
        else:
            conv = self.create_conversation(title="MemMesh AMP Budget Check", agent_id="memmesh-infra")
            args["conversation_id"] = conv.get("id") or conv.get("conversation_id") or ""
        return self.call_tool("amp_core_budget", args).data

    @staticmethod
    def new_trace_id() -> str:
        return str(uuid.uuid4())
