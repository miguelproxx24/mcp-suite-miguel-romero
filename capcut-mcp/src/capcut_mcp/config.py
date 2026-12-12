from __future__ import annotations

import os
from pathlib import Path

HOST = os.environ.get("CAPCUT_MCP_HOST", "127.0.0.1")
PORT = int(os.environ.get("CAPCUT_MCP_PORT", "8768"))
MCP_PATH = "/mcp"

PROJECT_DIR = Path(__file__).resolve().parents[2]
LOGS_DIR = PROJECT_DIR / "logs"
BACKUPS_DIR = PROJECT_DIR / "backups"
PREVIEWS_DIR = PROJECT_DIR / "previews"

for _d in (LOGS_DIR, BACKUPS_DIR, PREVIEWS_DIR):
    _d.mkdir(parents=True, exist_ok=True)

LOCAL_APPDATA = Path(os.environ.get("LOCALAPPDATA", str(Path.home() / "AppData" / "Local")))
CAPCUT_ROOT = Path(os.environ.get("CAPCUT_ROOT", str(LOCAL_APPDATA / "CapCut")))
CAPCUT_EXE = Path(os.environ.get("CAPCUT_EXE", str(CAPCUT_ROOT / "Apps" / "CapCut.exe")))
DRAFTS_DIR = Path(
    os.environ.get(
        "CAPCUT_DRAFTS_DIR",
        str(CAPCUT_ROOT / "User Data" / "Projects" / "com.lveditor.draft"),
    )
)
ROOT_META_FILE = DRAFTS_DIR / "root_meta_info.json"
