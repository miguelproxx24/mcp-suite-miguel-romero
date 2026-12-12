from __future__ import annotations

import json
import subprocess
import time
import urllib.error
import urllib.request
from typing import Any

from .config import LIVE_BASE_URL, PROJECT_DIR, RADIOCONDA_DIR

LIVE_SCRIPT = PROJECT_DIR / "live_grc.py"
RADIOCONDA_PYTHONW = RADIOCONDA_DIR / "pythonw.exe"
RADIOCONDA_PYTHON = RADIOCONDA_DIR / "python.exe"


class LiveGRCClient:
    def __init__(self, base_url: str = LIVE_BASE_URL) -> None:
        self.base_url = base_url.rstrip("/")

    def _request(self, path: str, payload: dict[str, Any] | None = None, timeout: float = 15.0) -> dict[str, Any]:
        url = f"{self.base_url}{path}"
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else None
        headers = {"Content-Type": "application/json; charset=utf-8"} if data is not None else {}
        req = urllib.request.Request(url, data=data, headers=headers, method="POST" if data is not None else "GET")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            raw = exc.read().decode("utf-8", errors="ignore")
            try:
                detail = json.loads(raw).get("error", raw)
            except Exception:
                detail = raw
            raise RuntimeError(f"Error en GNU Radio Live ({exc.code}): {detail}") from exc
        except urllib.error.URLError as exc:
            raise RuntimeError(
                "GNU Radio Live no esta activo en 127.0.0.1:8769. "
                "Abre 'GNU Radio Live (MCP)' o llama primero a live_launch_grc."
            ) from exc

    def is_alive(self) -> bool:
        try:
            res = self._request("/status", timeout=2.0)
            return bool(res.get("live"))
        except Exception:
            return False

    def get_status(self) -> dict[str, Any]:
        return self._request("/status", timeout=8.0)

    def action(self, action_name: str, **kwargs: Any) -> dict[str, Any]:
        payload: dict[str, Any] = {"action": action_name}
        payload.update({k: v for k, v in kwargs.items() if v is not None})
        return self._request("/action", payload=payload, timeout=15.0)

    def launch(self, file_path: str | None = None, wait_seconds: int = 18) -> dict[str, Any]:
        if self.is_alive():
            if file_path:
                return self.action("open_file", file_path=file_path)
            return {"already_running": True, "status": self.get_status()}

        exe = RADIOCONDA_PYTHONW if RADIOCONDA_PYTHONW.exists() else RADIOCONDA_PYTHON
        args = [str(exe), str(LIVE_SCRIPT)]
        if file_path:
            args.append(str(file_path))

        subprocess.Popen(args, cwd=str(LIVE_SCRIPT.parent))
        deadline = time.time() + wait_seconds
        while time.time() < deadline:
            if self.is_alive():
                return {"launched": True, "status": self.get_status()}
            time.sleep(0.8)

        raise RuntimeError(
            "Se lanzo GNU Radio Live pero aun no respondio en el puerto 8769. "
            "Espera unos segundos y vuelve a consultar live_get_status."
        )
