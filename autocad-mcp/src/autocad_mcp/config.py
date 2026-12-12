from __future__ import annotations

import os
from pathlib import Path

HOST = os.environ.get("AUTOCAD_MCP_HOST", "127.0.0.1")
PORT = int(os.environ.get("AUTOCAD_MCP_PORT", "8765"))
MCP_PATH = "/mcp"

PROJECT_DIR = Path(__file__).resolve().parents[2]
LOGS_DIR = PROJECT_DIR / "logs"
LOGS_DIR.mkdir(parents=True, exist_ok=True)
LOG_FILE = LOGS_DIR / "autocad_mcp.log"
