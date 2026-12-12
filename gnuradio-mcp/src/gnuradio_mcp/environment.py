from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path
from typing import Any

import yaml

from .config import RADIOCONDA_DIR

CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)


class RadioCondaEnv:
    def __init__(self, root: Path | None = None) -> None:
        self.root = root or RADIOCONDA_DIR
        self._block_cache: dict[str, dict[str, Any]] | None = None

    def env_vars(self) -> dict[str, str]:
        env = os.environ.copy()
        if self.root.exists():
            env["CONDA_PREFIX"] = str(self.root)
            extra_paths = [
                self.root,
                self.root / "Scripts",
                self.root / "Library" / "bin",
                self.root / "Library" / "mingw-w64" / "bin",
                self.root / "Library" / "usr" / "bin",
            ]
            prefix = os.pathsep.join(str(p) for p in extra_paths if p.exists())
            env["PATH"] = prefix + os.pathsep + env.get("PATH", "")
            typelib = self.root / "Library" / "lib" / "girepository-1.0"
            if typelib.exists():
                env["GI_TYPELIB_PATH"] = str(typelib)
            share = self.root / "Library" / "share"
            if share.exists():
                env["XDG_DATA_DIRS"] = str(share)
        return env

    def find_executable(self, names: list[str]) -> str | None:
        search_dirs = [
            self.root,
            self.root / "Scripts",
            self.root / "Library" / "bin",
        ]
        for d in search_dirs:
            for n in names:
                cand = d / n
                if cand.exists():
                    return str(cand)
        for n in names:
            found = shutil.which(n)
            if found:
                return found
        return None

    @property
    def python_exe(self) -> str | None:
        return self.find_executable(["python.exe", "python"])

    @property
    def pythonw_exe(self) -> str | None:
        return self.find_executable(["pythonw.exe", "python.exe", "python"])

    @property
    def grcc_exe(self) -> str | None:
        return self.find_executable(["grcc.exe", "grcc.bat", "grcc"])

    @property
    def grc_exe(self) -> str | None:
        return self.find_executable(["gnuradio-companion.exe", "gnuradio-companion.bat", "gnuradio-companion"])

    @property
    def blocks_dir(self) -> Path:
        return self.root / "Library" / "share" / "gnuradio" / "grc" / "blocks"

    def run_cmd(self, args: list[str], cwd: Path | None = None, timeout: int = 30) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            args,
            cwd=str(cwd) if cwd else None,
            env=self.env_vars(),
            capture_output=True,
            text=True,
            timeout=timeout,
            creationflags=CREATE_NO_WINDOW,
        )

    def get_status(self) -> dict[str, Any]:
        version = "desconocida"
        if self.python_exe:
            try:
                res = self.run_cmd([self.python_exe, "-c", "from gnuradio import gr; print(gr.version())"], timeout=15)
                if res.returncode == 0 and res.stdout.strip():
                    version = res.stdout.strip().splitlines()[-1]
            except Exception:
                pass
        blocks_count = len(self._load_block_catalog()) if self.blocks_dir.exists() else 0
        return {
            "radioconda_exists": self.root.exists(),
            "radioconda_dir": str(self.root),
            "gnuradio_version": version,
            "python_exe": self.python_exe,
            "grcc_exe": self.grcc_exe,
            "grc_exe": self.grc_exe,
            "blocks_dir_exists": self.blocks_dir.exists(),
            "indexed_blocks": blocks_count,
        }

    def list_sdr_devices(self) -> dict[str, Any]:
        soapy_util = self.find_executable(["SoapySDRUtil.exe", "SoapySDRUtil"])
        devices: list[dict[str, Any]] = []
        raw_output = ""
        if soapy_util:
            try:
                res = self.run_cmd([soapy_util, "--find"], timeout=15)
                raw_output = (res.stdout or "") + ("\n" + res.stderr if res.stderr else "")
                current: dict[str, str] = {}
                for line in raw_output.splitlines():
                    stripped = line.strip()
                    if stripped.startswith("Found device"):
                        if current:
                            devices.append(current)
                        current = {"header": stripped}
                    elif "=" in stripped and current:
                        k, v = stripped.split("=", 1)
                        current[k.strip()] = v.strip()
                if current:
                    devices.append(current)
            except Exception as exc:
                raw_output = str(exc)
        return {
            "soapy_util": soapy_util,
            "device_count": len(devices),
            "devices": devices,
            "raw_output": raw_output.strip(),
        }

    def _load_block_catalog(self) -> dict[str, dict[str, Any]]:
        if self._block_cache is not None:
            return self._block_cache
        catalog: dict[str, dict[str, Any]] = {}
        if self.blocks_dir.exists():
            for yml_file in sorted(self.blocks_dir.glob("*.block.yml")):
                try:
                    data = yaml.safe_load(yml_file.read_text(encoding="utf-8", errors="ignore"))
                    if isinstance(data, dict) and data.get("id"):
                        bid = str(data["id"])
                        catalog[bid] = {
                            "id": bid,
                            "label": str(data.get("label", bid)),
                            "category": str(data.get("category", "")),
                            "file": str(yml_file),
                            "parameters": data.get("parameters") or [],
                            "inputs": data.get("inputs") or [],
                            "outputs": data.get("outputs") or [],
                            "documentation": str(data.get("documentation", ""))[:800],
                        }
                except Exception:
                    continue
        self._block_cache = catalog
        return catalog

    def search_blocks(self, query: str, limit: int = 25) -> list[dict[str, Any]]:
        q = query.strip().lower()
        catalog = self._load_block_catalog()
        matches = []
        for b in catalog.values():
            hay = f"{b['id']} {b['label']} {b['category']}".lower()
            if not q or q in hay:
                matches.append(
                    {
                        "id": b["id"],
                        "label": b["label"],
                        "category": b["category"],
                    }
                )
            if len(matches) >= max(1, int(limit)):
                break
        return matches

    def get_block_info(self, block_id: str) -> dict[str, Any]:
        catalog = self._load_block_catalog()
        if block_id not in catalog:
            raise ValueError(f"Bloque '{block_id}' no encontrado en el catalogo de GNU Radio.")
        b = catalog[block_id]
        params = [
            {
                "id": p.get("id"),
                "label": p.get("label"),
                "dtype": p.get("dtype"),
                "default": p.get("default"),
                "options": p.get("options"),
            }
            for p in b["parameters"]
            if isinstance(p, dict)
        ]
        return {
            "id": b["id"],
            "label": b["label"],
            "category": b["category"],
            "parameters": params,
            "inputs": b["inputs"],
            "outputs": b["outputs"],
            "documentation": b["documentation"],
        }
