from __future__ import annotations

import os
from pathlib import Path

HOST = os.environ.get("VISUALSTUDIO_MCP_HOST", "127.0.0.1")
PORT = int(os.environ.get("VISUALSTUDIO_MCP_PORT", "8767"))
MCP_PATH = "/mcp"

PROJECT_DIR = Path(__file__).resolve().parents[2]
LOGS_DIR = PROJECT_DIR / "logs"
WORKSPACES_DIR = Path(os.environ.get("VISUALSTUDIO_WORKSPACES_DIR", str(PROJECT_DIR / "workspaces")))

for _d in (LOGS_DIR, WORKSPACES_DIR):
    _d.mkdir(parents=True, exist_ok=True)
