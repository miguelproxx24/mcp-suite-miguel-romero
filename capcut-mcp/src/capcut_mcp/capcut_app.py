from __future__ import annotations

import subprocess
import time
from typing import Any

from .config import CAPCUT_EXE, CAPCUT_ROOT, DRAFTS_DIR
from .media_probe import get_ffmpeg_exe, get_ffprobe_exe

CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)


class CapCutAppController:
    def list_installed_versions(self) -> list[str]:
        apps_dir = CAPCUT_ROOT / "Apps"
        if not apps_dir.exists():
            return []
        return sorted(d.name for d in apps_dir.iterdir() if d.is_dir() and d.name[0].isdigit())

    def is_running(self) -> bool:
        res = subprocess.run(
            ["tasklist", "/FI", "IMAGENAME eq CapCut.exe", "/NH"],
            capture_output=True,
            text=True,
            timeout=10,
            creationflags=CREATE_NO_WINDOW,
        )
        return "CapCut.exe" in (res.stdout or "")

    def get_status(self) -> dict[str, Any]:
        versions = self.list_installed_versions()
        return {
            "capcut_installed": CAPCUT_EXE.exists(),
            "capcut_exe": str(CAPCUT_EXE),
            "installed_versions": versions,
            "latest_version": versions[-1] if versions else "desconocida",
            "drafts_dir_exists": DRAFTS_DIR.exists(),
            "drafts_dir": str(DRAFTS_DIR),
            "capcut_running": self.is_running(),
            "ffmpeg_exe": get_ffmpeg_exe(),
            "ffprobe_exe": get_ffprobe_exe(),
        }

    def close_capcut(self) -> bool:
        if not self.is_running():
            return False
        subprocess.run(
            ["taskkill", "/IM", "CapCut.exe", "/F"],
            capture_output=True,
            text=True,
            timeout=15,
            creationflags=CREATE_NO_WINDOW,
        )
        time.sleep(1.5)
        return True

    def open_or_reload(self, restart_if_running: bool = True) -> dict[str, Any]:
        if not CAPCUT_EXE.exists():
            raise FileNotFoundError(f"No se encontro CapCut.exe en {CAPCUT_EXE}")
        was_running = self.is_running()
        restarted = False
        if was_running and restart_if_running:
            self.close_capcut()
            restarted = True
        if not self.is_running():
            proc = subprocess.Popen([str(CAPCUT_EXE)], cwd=str(CAPCUT_EXE.parent))
            return {"opened": True, "restarted": restarted, "pid": proc.pid, "exe": str(CAPCUT_EXE)}
        return {"opened": False, "already_running": True, "restarted": False}
