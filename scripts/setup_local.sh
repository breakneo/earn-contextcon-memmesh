#!/usr/bin/env bash
set -euo pipefail

export PATH="$HOME/.local/bin:$PATH"

if ! command -v meko >/dev/null 2>&1; then
  echo "Installing Meko..."
  curl -fsSL https://mekodata.ai/install.sh | sh -s -- --non-interactive --no-service
fi

# Ensure macOS symlinked install resolves bundled context_engine reliably
if [ -d "$HOME/.local/share/meko/app/current/context_engine" ] && [ ! -f "$HOME/.meko/config.toml" ]; then
  mkdir -p "$HOME/.meko"
  printf '[context_engine]\ndir = "%s/.local/share/meko/app/current/context_engine"\n' "$HOME" > "$HOME/.meko/config.toml"
fi

meko start || true
docker compose up -d
uv venv
source .venv/bin/activate
uv pip install -e ".[dev]"
memmesh status
memmesh run-all
pytest -v
echo "MemMesh ready! Run 'memmesh serve' and open http://127.0.0.1:8787"
