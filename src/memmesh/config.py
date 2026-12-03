"""配置加载模块：支持本地 Meko 与 Meko Cloud + AMP Serverless Postgres 无缝切换。"""

from __future__ import annotations

import os
import subprocess
from dataclasses import dataclass
from pathlib import Path


def _read_local_meko_token() -> str:
    """自动读取本地 Meko 的 client token（优先级：环境变量 > ~/.meko/client.token > meko token 命令）。"""
    env_token = os.getenv("MEKO_TOKEN") or os.getenv("MEKO_API_KEY")
    if env_token:
        return env_token.strip()

    token_file = Path(os.getenv("MEKO_HOME", str(Path.home() / ".meko"))) / "client.token"
    if token_file.is_file():
        return token_file.read_text(encoding="utf-8").strip()

    meko_bin = Path.home() / ".local" / "bin" / "meko"
    cmd = [str(meko_bin) if meko_bin.exists() else "meko", "token"]
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=5, check=True)
        return res.stdout.strip()
    except Exception:
        return ""


def _load_dotenv_local(repo_root: Path) -> None:
    """自动加载本地未入库的 .env.local（用于安全保存 Meko Cloud AMP Postgres DSN）。"""
    env_file = repo_root / ".env.local"
    if not env_file.is_file():
        return
    for raw_line in env_file.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k = k.strip()
        v = v.strip().strip('"').strip("'")
        if k and k not in os.environ:
            os.environ[k] = v


@dataclass(frozen=True)
class MemMeshConfig:
    """MemMesh 运行时配置。"""

    meko_base_url: str
    meko_token: str
    datapack_name: str
    pg_dsn: str
    pg_mode: str
    repo_root: Path

    @classmethod
    def from_env(cls) -> "MemMeshConfig":
        repo_root = Path(os.getenv("MEMMESH_ROOT", Path(__file__).resolve().parents[2]))
        _load_dotenv_local(repo_root)
        base_url = os.getenv("MEKO_URL", "http://127.0.0.1:7777").rstrip("/")
        token = _read_local_meko_token()
        datapack_name = os.getenv("MEMMESH_DATAPACK", "memmesh-acme-payments")
        pg_dsn = os.getenv(
            "MEMMESH_PG_DSN",
            "postgresql://memmesh:memmesh_local_dev@127.0.0.1:55432/memmesh",
        )
        pg_mode = os.getenv("MEMMESH_PG_MODE", "local-postgres-amp-compat")
        if "mekodata" in pg_dsn or ("amp" in pg_mode.lower() and "local" not in pg_mode.lower()):
            pg_mode = "meko-cloud-amp-postgres"
        return cls(
            meko_base_url=base_url,
            meko_token=token,
            datapack_name=datapack_name,
            pg_dsn=pg_dsn,
            pg_mode=pg_mode,
            repo_root=repo_root,
        )
