param(
    [string]$PythonExe = ""
)

$baseDir = Split-Path -Parent $PSScriptRoot
if (-not $PythonExe) {
    foreach ($cand in @("autocad-mcp", "gnuradio-mcp", "visualstudio-mcp", "capcut-mcp")) {
        $p = Join-Path $baseDir "$cand\.venv\Scripts\python.exe"
        if (Test-Path $p) {
            $PythonExe = $p
            break
        }
    }
}
if (-not $PythonExe) {
    $PythonExe = "python"
}

$pyCode = @'
import json
from pathlib import Path

endpoints = {
    "autocad": "http://127.0.0.1:8765/mcp",
    "gnuradio": "http://127.0.0.1:8766/mcp",
    "visualstudio": "http://127.0.0.1:8767/mcp",
    "capcut": "http://127.0.0.1:8768/mcp",
}

ag_root = Path.home() / ".gemini"
ag_files = list(ag_root.rglob("mcp_config.json")) if ag_root.exists() else []
for p in ag_files:
    try:
        cfg = json.loads(p.read_text(encoding="utf-8"))
        servers = cfg.setdefault("mcpServers", {})
        for k, url in endpoints.items():
            servers[k] = {"serverUrl": url}
        p.write_text(json.dumps(cfg, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print("[Antigravity] Registrado ->", p)
    except Exception as exc:
        print("[Antigravity] Error ->", p, exc)

oc_path = Path.home() / ".config" / "opencode" / "opencode.jsonc"
oc_path.parent.mkdir(parents=True, exist_ok=True)
cfg = json.loads(oc_path.read_text(encoding="utf-8")) if oc_path.exists() else {}
servers = cfg.setdefault("mcp", {}).setdefault("servers", {})
for k, url in endpoints.items():
    servers[k] = {
        "type": "remote",
        "url": url,
        "disabled": False,
        "timeout": {"startup": 30000, "catalog": 30000, "execution": 120000},
    }
oc_path.write_text(json.dumps(cfg, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print("[OpenCode] Registrado ->", oc_path)
'@

$pyCode | & $PythonExe -
