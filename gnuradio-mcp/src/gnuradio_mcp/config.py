from __future__ import annotations

import os
from pathlib import Path

HOST = os.environ.get("GNURADIO_MCP_HOST", "127.0.0.1")
PORT = int(os.environ.get("GNURADIO_MCP_PORT", "8766"))
MCP_PATH = "/mcp"

LIVE_BRIDGE_HOST = os.environ.get("GRC_LIVE_HOST", "127.0.0.1")
LIVE_BRIDGE_PORT = int(os.environ.get("GRC_LIVE_PORT", "8769"))
LIVE_BASE_URL = os.environ.get("GRC_LIVE_URL", f"http://{LIVE_BRIDGE_HOST}:{LIVE_BRIDGE_PORT}")

PROJECT_DIR = Path(__file__).resolve().parents[2]
LOGS_DIR = PROJECT_DIR / "logs"
FLOWGRAPHS_DIR = Path(os.environ.get("GNURADIO_FLOWGRAPHS_DIR", str(PROJECT_DIR / "flowgraphs")))

for _d in (LOGS_DIR, FLOWGRAPHS_DIR):
    _d.mkdir(parents=True, exist_ok=True)

RADIOCONDA_DIR = Path(os.environ.get("RADIOCONDA_DIR", str(Path.home() / "radioconda")))
