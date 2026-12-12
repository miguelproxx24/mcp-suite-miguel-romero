import socket
import subprocess
import time
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent
PYTHON_EXE = PROJECT_DIR / ".venv" / "Scripts" / "python.exe"
LOG_FILE = PROJECT_DIR / "logs" / "supervisor.log"
LOG_FILE.parent.mkdir(exist_ok=True)
CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)


def port_in_use(port: int = 8767) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        return s.connect_ex(("127.0.0.1", port)) == 0


if port_in_use(8767):
    raise SystemExit(0)

while True:
    try:
        proc = subprocess.Popen(
            [str(PYTHON_EXE), "-m", "src.visualstudio_mcp.server", "--transport", "http"],
            cwd=str(PROJECT_DIR),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=CREATE_NO_WINDOW,
        )
        code = proc.wait()
        with LOG_FILE.open("a", encoding="utf-8") as f:
            f.write(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] Servidor cerrado (codigo {code}). Reiniciando en 3s...\n")
    except Exception as exc:
        with LOG_FILE.open("a", encoding="utf-8") as f:
            f.write(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] Error supervisor: {exc}\n")
    time.sleep(3)
