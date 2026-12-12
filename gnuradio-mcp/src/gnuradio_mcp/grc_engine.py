from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

import yaml

from .config import FLOWGRAPHS_DIR
from .environment import RadioCondaEnv


class GRCEngine:
    def __init__(self, env: RadioCondaEnv) -> None:
        self.env = env
        self._running: dict[str, subprocess.Popen[str]] = {}

    def _resolve_path(self, name: str) -> Path:
        p = Path(name)
        if p.is_absolute():
            return p if p.suffix == ".grc" else p.with_suffix(".grc")
        fname = name if name.endswith(".grc") else f"{name}.grc"
        return FLOWGRAPHS_DIR / fname

    def _load_grc(self, name: str) -> tuple[Path, dict[str, Any]]:
        path = self._resolve_path(name)
        if not path.exists():
            raise FileNotFoundError(f"No existe el flowgraph: {path}")
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError(f"Formato YAML invalido en {path}")
        return path, data

    def _save_grc(self, path: Path, data: dict[str, Any]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True), encoding="utf-8")

    def list_flowgraphs(self) -> list[dict[str, Any]]:
        items = []
        for f in sorted(FLOWGRAPHS_DIR.rglob("*.grc"), key=lambda x: x.stat().st_mtime, reverse=True):
            items.append({"name": f.stem, "path": str(f), "size_bytes": f.stat().st_size})
        return items

    def create_flowgraph(
        self,
        name: str,
        title: str | None = None,
        samp_rate: float = 32000.0,
        generate_options: str = "qt_gui",
        overwrite: bool = False,
    ) -> dict[str, Any]:
        path = self._resolve_path(name)
        if path.exists() and not overwrite:
            raise FileExistsError(f"Ya existe el archivo {path}. Usa overwrite=True para reemplazarlo.")
        fg_id = path.stem.replace("-", "_").replace(" ", "_")
        data = {
            "options": {
                "parameters": {
                    "author": "Miguel Romero",
                    "catch_exceptions": "True",
                    "category": "[GRC Hier Blocks]",
                    "cmake_opt": "",
                    "comment": "",
                    "copyright": "",
                    "description": "",
                    "gen_cmake": "On",
                    "gen_linking": "dynamic",
                    "generate_options": generate_options,
                    "hier_block_src_path": ".:",
                    "id": fg_id,
                    "max_nouts": "0",
                    "output_language": "python",
                    "placement": "(0,0)",
                    "qt_qss_theme": "",
                    "realtime_scheduling": "",
                    "run": "True",
                    "run_command": "{python} -u {filename}",
                    "run_options": "prompt",
                    "sizing_mode": "fixed",
                    "thread_safe_setters": "",
                    "title": title or fg_id,
                    "window_size": "(1280,800)",
                },
                "states": {"bus_sink": False, "bus_source": False, "bus_structure": None, "coordinate": [8, 8], "rotation": 0, "state": "enabled"},
            },
            "blocks": [
                {
                    "name": "samp_rate",
                    "id": "variable",
                    "parameters": {"comment": "", "value": str(int(samp_rate) if float(samp_rate).is_integer() else samp_rate)},
                    "states": {"bus_sink": False, "bus_source": False, "bus_structure": None, "coordinate": [184, 8], "rotation": 0, "state": "enabled"},
                }
            ],
            "connections": [],
            "metadata": {"file_format": 1, "grc_version": "3.10.12.0"},
        }
        self._save_grc(path, data)
        return {"created": True, "path": str(path), "id": fg_id, "samp_rate": samp_rate}

    def inspect_flowgraph(self, name: str) -> dict[str, Any]:
        path, data = self._load_grc(name)
        blocks = [
            {
                "name": b.get("name"),
                "id": b.get("id"),
                "coordinate": (b.get("states") or {}).get("coordinate", [0, 0]),
                "parameters": b.get("parameters") or {},
            }
            for b in data.get("blocks", [])
        ]
        return {
            "path": str(path),
            "options": (data.get("options") or {}).get("parameters", {}),
            "block_count": len(blocks),
            "blocks": blocks,
            "connections": data.get("connections", []),
        }

    def add_block(
        self,
        flowgraph: str,
        block_id: str,
        instance_name: str,
        parameters: dict[str, Any] | None = None,
        x: int = 240,
        y: int = 200,
    ) -> dict[str, Any]:
        path, data = self._load_grc(flowgraph)
        blocks = data.setdefault("blocks", [])
        if any(b.get("name") == instance_name for b in blocks):
            raise ValueError(f"Ya existe un bloque llamado '{instance_name}' en {path.name}.")
        block_entry = {
            "name": instance_name,
            "id": block_id,
            "parameters": {str(k): str(v) for k, v in (parameters or {}).items()},
            "states": {
                "bus_sink": False,
                "bus_source": False,
                "bus_structure": None,
                "coordinate": [int(x), int(y)],
                "rotation": 0,
                "state": "enabled",
            },
        }
        blocks.append(block_entry)
        self._save_grc(path, data)
        return {"added": True, "flowgraph": str(path), "instance_name": instance_name, "block_id": block_id}

    def update_block(
        self,
        flowgraph: str,
        instance_name: str,
        parameters: dict[str, Any] | None = None,
        x: int | None = None,
        y: int | None = None,
    ) -> dict[str, Any]:
        path, data = self._load_grc(flowgraph)
        if instance_name == "options":
            opts = data.setdefault("options", {}).setdefault("parameters", {})
            for k, v in (parameters or {}).items():
                opts[str(k)] = str(v)
            self._save_grc(path, data)
            return {"updated": True, "instance_name": "options"}
        block = next((b for b in data.get("blocks", []) if b.get("name") == instance_name), None)
        if block is None:
            raise ValueError(f"No existe el bloque '{instance_name}' en {path.name}.")
        pdict = block.setdefault("parameters", {})
        for k, v in (parameters or {}).items():
            pdict[str(k)] = str(v)
        if x is not None and y is not None:
            block.setdefault("states", {})["coordinate"] = [int(x), int(y)]
        self._save_grc(path, data)
        return {"updated": True, "instance_name": instance_name, "parameters": pdict}

    def remove_block(self, flowgraph: str, instance_name: str) -> dict[str, Any]:
        path, data = self._load_grc(flowgraph)
        before = len(data.get("blocks", []))
        data["blocks"] = [b for b in data.get("blocks", []) if b.get("name") != instance_name]
        if len(data["blocks"]) == before:
            raise ValueError(f"No existe el bloque '{instance_name}' en {path.name}.")
        data["connections"] = [
            c for c in data.get("connections", []) if len(c) >= 4 and c[0] != instance_name and c[2] != instance_name
        ]
        self._save_grc(path, data)
        return {"removed": True, "instance_name": instance_name}

    def connect_blocks(
        self,
        flowgraph: str,
        src_block: str,
        src_port: str,
        dst_block: str,
        dst_port: str,
    ) -> dict[str, Any]:
        path, data = self._load_grc(flowgraph)
        conn = [src_block, str(src_port), dst_block, str(dst_port)]
        conns = data.setdefault("connections", [])
        if conn not in conns:
            conns.append(conn)
        self._save_grc(path, data)
        return {"connected": True, "connection": conn}

    def disconnect_blocks(
        self,
        flowgraph: str,
        src_block: str,
        src_port: str,
        dst_block: str,
        dst_port: str,
    ) -> dict[str, Any]:
        path, data = self._load_grc(flowgraph)
        target = [src_block, str(src_port), dst_block, str(dst_port)]
        before = len(data.get("connections", []))
        data["connections"] = [c for c in data.get("connections", []) if [str(x) for x in c] != target]
        self._save_grc(path, data)
        return {"disconnected": len(data["connections"]) < before, "connection": target}

    def compile_flowgraph(self, name: str) -> dict[str, Any]:
        path = self._resolve_path(name)
        if not path.exists():
            raise FileNotFoundError(f"No existe {path}")
        grcc = self.env.grcc_exe
        if not grcc:
            raise RuntimeError("No se encontro grcc en radioconda.")
        res = self.env.run_cmd([grcc, "-o", str(path.parent), str(path)], cwd=path.parent, timeout=60)
        return {
            "compiled": res.returncode == 0,
            "returncode": res.returncode,
            "stdout": res.stdout.strip(),
            "stderr": res.stderr.strip(),
            "output_dir": str(path.parent),
        }

    def open_in_grc(self, name: str) -> dict[str, Any]:
        path = self._resolve_path(name)
        grc = self.env.grc_exe
        if not grc:
            raise RuntimeError("No se encontro gnuradio-companion en radioconda.")
        proc = subprocess.Popen([grc, str(path)], cwd=str(path.parent), env=self.env.env_vars())
        return {"opened": True, "pid": proc.pid, "path": str(path)}

    def run_flowgraph(self, name: str) -> dict[str, Any]:
        path, data = self._load_grc(name)
        comp = self.compile_flowgraph(str(path))
        if not comp["compiled"]:
            raise RuntimeError(f"Error compilando {path.name}: {comp['stderr'] or comp['stdout']}")
        fg_id = (data.get("options") or {}).get("parameters", {}).get("id", path.stem)
        py_script = path.parent / f"{fg_id}.py"
        if not py_script.exists():
            raise FileNotFoundError(f"No se encontro el script generado {py_script}")
        if not self.env.python_exe:
            raise RuntimeError("No se encontro python.exe en radioconda.")
        proc = subprocess.Popen([self.env.python_exe, "-u", str(py_script)], cwd=str(path.parent), env=self.env.env_vars())
        self._running[path.stem] = proc
        return {"running": True, "name": path.stem, "pid": proc.pid, "script": str(py_script)}

    def stop_flowgraph(self, name: str | None = None) -> dict[str, Any]:
        stopped = []
        targets = [name] if name else list(self._running.keys())
        for k in targets:
            proc = self._running.pop(k, None)
            if proc and proc.poll() is None:
                proc.terminate()
                stopped.append(k)
        return {"stopped": stopped}
