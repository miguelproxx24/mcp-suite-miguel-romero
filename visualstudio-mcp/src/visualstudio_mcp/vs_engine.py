from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

from .config import WORKSPACES_DIR

CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)


class VisualStudioEngine:
    def __init__(self, workspaces_dir: Path | None = None) -> None:
        self.workspaces_dir = workspaces_dir or WORKSPACES_DIR
        self.workspaces_dir.mkdir(parents=True, exist_ok=True)

    def _run(self, args: list[str], cwd: Path | None = None, timeout: int = 120) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            args,
            cwd=str(cwd) if cwd else None,
            capture_output=True,
            text=True,
            timeout=timeout,
            creationflags=CREATE_NO_WINDOW,
        )

    def _find_vswhere(self) -> Path | None:
        pf86 = Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"))
        cand = pf86 / "Microsoft Visual Studio" / "Installer" / "vswhere.exe"
        return cand if cand.exists() else None

    def _detect_vs_installations(self) -> list[dict[str, Any]]:
        vswhere = self._find_vswhere()
        if not vswhere:
            return []
        try:
            res = self._run([str(vswhere), "-all", "-prerelease", "-format", "json"], timeout=15)
            if res.returncode == 0 and res.stdout.strip():
                raw = json.loads(res.stdout)
                return [
                    {
                        "display_name": item.get("displayName", ""),
                        "version": item.get("installationVersion", ""),
                        "path": item.get("installationPath", ""),
                        "devenv": item.get("productPath", ""),
                    }
                    for item in raw
                ]
        except Exception:
            pass
        return []

    def _devenv_exe(self) -> str | None:
        installs = self._detect_vs_installations()
        for inst in installs:
            p = Path(inst.get("devenv") or "")
            if p.exists():
                return str(p)
            alt = Path(inst.get("path") or "") / "Common7" / "IDE" / "devenv.exe"
            if alt.exists():
                return str(alt)
        return shutil.which("devenv")

    def _msbuild_exe(self) -> str | None:
        installs = self._detect_vs_installations()
        for inst in installs:
            base = Path(inst.get("path") or "")
            for cand in (
                base / "MSBuild" / "Current" / "Bin" / "amd64" / "MSBuild.exe",
                base / "MSBuild" / "Current" / "Bin" / "MSBuild.exe",
            ):
                if cand.exists():
                    return str(cand)
        return shutil.which("MSBuild")

    def _dotnet_exe(self) -> str:
        exe = shutil.which("dotnet")
        if not exe:
            raise RuntimeError("No se encontro dotnet SDK en el PATH.")
        return exe

    def _resolve_target(self, target: str) -> Path:
        p = Path(target)
        if p.is_absolute():
            return p.resolve()
        return (self.workspaces_dir / target).resolve()

    def get_status(self) -> dict[str, Any]:
        dotnet = shutil.which("dotnet")
        dotnet_version = "no detectado"
        sdks: list[str] = []
        if dotnet:
            r_ver = self._run([dotnet, "--version"], timeout=15)
            if r_ver.returncode == 0:
                dotnet_version = r_ver.stdout.strip()
            r_sdks = self._run([dotnet, "--list-sdks"], timeout=15)
            if r_sdks.returncode == 0:
                sdks = [ln.strip() for ln in r_sdks.stdout.splitlines() if ln.strip()]
        installs = self._detect_vs_installations()
        return {
            "dotnet_exe": dotnet,
            "dotnet_version": dotnet_version,
            "installed_sdks": sdks,
            "visual_studio_installations": installs,
            "devenv_exe": self._devenv_exe(),
            "msbuild_exe": self._msbuild_exe(),
            "workspaces_dir": str(self.workspaces_dir),
        }

    def list_templates(self, filter_text: str | None = None) -> dict[str, Any]:
        dotnet = self._dotnet_exe()
        cmd = [dotnet, "new", "list"]
        if filter_text:
            cmd.append(filter_text)
        res = self._run(cmd, timeout=30)
        return {"returncode": res.returncode, "output": (res.stdout or res.stderr).strip()}

    def list_workspaces(self) -> list[dict[str, Any]]:
        results = []
        for item in sorted(self.workspaces_dir.iterdir(), key=lambda x: x.stat().st_mtime, reverse=True):
            if not item.is_dir():
                continue
            slns = [p.name for p in item.glob("*.sln*")]
            projs = [str(p.relative_to(item)) for p in item.rglob("*.*proj")]
            results.append({"name": item.name, "path": str(item), "solutions": slns, "projects": projs})
        return results

    def create_solution(self, name: str, directory: str | None = None) -> dict[str, Any]:
        dotnet = self._dotnet_exe()
        safe = re.sub(r'[<>:"/\\|?*]+', "_", name).strip()
        target_dir = self._resolve_target(directory) if directory else (self.workspaces_dir / safe)
        target_dir.mkdir(parents=True, exist_ok=True)
        res = self._run([dotnet, "new", "sln", "-n", safe, "--force"], cwd=target_dir)
        if res.returncode != 0:
            raise RuntimeError(res.stderr or res.stdout)
        sln_files = list(target_dir.glob(f"{safe}.sln*"))
        return {
            "created": True,
            "name": safe,
            "directory": str(target_dir),
            "solution_file": str(sln_files[0]) if sln_files else str(target_dir / f"{safe}.sln"),
            "output": res.stdout.strip(),
        }

    def create_project(
        self,
        name: str,
        template: str = "console",
        language: str = "C#",
        framework: str | None = None,
        solution_path: str | None = None,
        output_dir: str | None = None,
    ) -> dict[str, Any]:
        dotnet = self._dotnet_exe()
        safe = re.sub(r'[<>:"/\\|?*]+', "_", name).strip()
        if output_dir:
            proj_dir = self._resolve_target(output_dir)
        elif solution_path:
            sln = self._resolve_target(solution_path)
            proj_dir = (sln.parent if sln.is_file() else sln) / safe
        else:
            proj_dir = self.workspaces_dir / safe
        proj_dir.mkdir(parents=True, exist_ok=True)

        cmd = [dotnet, "new", template, "-n", safe, "-lang", language, "-o", str(proj_dir), "--force"]
        if framework:
            cmd.extend(["-f", framework])
        res = self._run(cmd, cwd=proj_dir)
        if res.returncode != 0:
            raise RuntimeError(res.stderr or res.stdout)

        proj_files = list(proj_dir.glob("*.*proj"))
        proj_file = proj_files[0] if proj_files else None
        added_to_sln = False
        if solution_path and proj_file:
            sln_target = self._resolve_target(solution_path)
            r_add = self._run([dotnet, "sln", str(sln_target), "add", str(proj_file)], cwd=sln_target.parent)
            added_to_sln = r_add.returncode == 0

        return {
            "created": True,
            "name": safe,
            "template": template,
            "language": language,
            "project_dir": str(proj_dir),
            "project_file": str(proj_file) if proj_file else None,
            "added_to_solution": added_to_sln,
        }

    def inspect_project(self, project_path: str) -> dict[str, Any]:
        p = self._resolve_target(project_path)
        if p.is_dir():
            cands = list(p.glob("*.*proj"))
            if not cands:
                raise FileNotFoundError(f"No se encontro archivo .csproj/.vbproj en {p}")
            p = cands[0]
        if not p.exists():
            raise FileNotFoundError(f"No existe el proyecto: {p}")

        tree = ET.parse(p)
        root = tree.getroot()
        props: dict[str, str] = {}
        for pg in root.findall(".//PropertyGroup"):
            for child in pg:
                tag = child.tag.split("}")[-1]
                if child.text and child.text.strip():
                    props[tag] = child.text.strip()
        packages = []
        for pr in root.findall(".//PackageReference"):
            packages.append({"include": pr.attrib.get("Include", ""), "version": pr.attrib.get("Version", "")})
        proj_refs = [pr.attrib.get("Include", "") for pr in root.findall(".//ProjectReference")]

        return {
            "project_file": str(p),
            "sdk": root.attrib.get("Sdk", ""),
            "properties": props,
            "packages": packages,
            "project_references": proj_refs,
        }

    def list_project_files(self, directory: str, max_files: int = 200) -> dict[str, Any]:
        base = self._resolve_target(directory)
        if not base.exists():
            raise FileNotFoundError(f"No existe el directorio: {base}")
        ignored = {"bin", "obj", ".git", ".vs", "node_modules"}
        files = []
        for f in sorted(base.rglob("*")):
            if f.is_file() and not any(part in ignored for part in f.parts):
                files.append(str(f.relative_to(base)))
                if len(files) >= max(1, int(max_files)):
                    break
        return {"directory": str(base), "count": len(files), "files": files}

    def read_source_file(self, file_path: str, start_line: int = 1, end_line: int | None = None) -> dict[str, Any]:
        p = self._resolve_target(file_path)
        if not p.exists():
            raise FileNotFoundError(f"No existe el archivo: {p}")
        lines = p.read_text(encoding="utf-8-sig", errors="replace").splitlines()
        s = max(1, int(start_line))
        e = min(len(lines), int(end_line)) if end_line else len(lines)
        snippet = "\n".join(f"{i}: {lines[i - 1]}" for i in range(s, e + 1))
        return {"path": str(p), "total_lines": len(lines), "start_line": s, "end_line": e, "content": snippet}

    def write_source_file(self, file_path: str, content: str) -> dict[str, Any]:
        p = self._resolve_target(file_path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8", newline="\n")
        return {"written": True, "path": str(p), "bytes": p.stat().st_size}

    def delete_source_file(self, file_path: str) -> dict[str, Any]:
        p = self._resolve_target(file_path)
        if not p.exists():
            raise FileNotFoundError(f"No existe el archivo: {p}")
        p.unlink()
        return {"deleted": True, "path": str(p)}

    def manage_nuget_package(
        self,
        project_path: str,
        package_name: str,
        action: str = "add",
        version: str | None = None,
    ) -> dict[str, Any]:
        dotnet = self._dotnet_exe()
        p = self._resolve_target(project_path)
        act = action.strip().lower()
        if act not in ("add", "remove"):
            raise ValueError("action debe ser 'add' o 'remove'.")
        cmd = [dotnet, act, str(p), "package", package_name]
        if act == "add" and version:
            cmd.extend(["--version", version])
        res = self._run(cmd, cwd=p.parent if p.is_file() else p)
        return {
            "ok": res.returncode == 0,
            "action": act,
            "package": package_name,
            "output": (res.stdout + "\n" + res.stderr).strip(),
        }

    def restore_dependencies(self, target_path: str) -> dict[str, Any]:
        dotnet = self._dotnet_exe()
        p = self._resolve_target(target_path)
        res = self._run([dotnet, "restore", str(p)], cwd=p.parent if p.is_file() else p)
        return {"ok": res.returncode == 0, "output": (res.stdout + "\n" + res.stderr).strip()}

    def build_project(
        self,
        target_path: str,
        configuration: str = "Debug",
        use_msbuild: bool = False,
    ) -> dict[str, Any]:
        p = self._resolve_target(target_path)
        cwd = p.parent if p.is_file() else p
        if use_msbuild:
            msb = self._msbuild_exe()
            if not msb:
                raise RuntimeError("No se encontro MSBuild.exe.")
            cmd = [msb, str(p), f"/p:Configuration={configuration}", "/nologo"]
        else:
            dotnet = self._dotnet_exe()
            cmd = [dotnet, "build", str(p), "-c", configuration, "--nologo"]
        res = self._run(cmd, cwd=cwd, timeout=180)
        combined = (res.stdout + "\n" + res.stderr).strip()
        errors = [ln.strip() for ln in combined.splitlines() if ": error " in ln]
        warnings = [ln.strip() for ln in combined.splitlines() if ": warning " in ln]
        return {
            "succeeded": res.returncode == 0,
            "returncode": res.returncode,
            "configuration": configuration,
            "error_count": len(errors),
            "warning_count": len(warnings),
            "errors": errors[:50],
            "warnings": warnings[:50],
            "output": combined[-4000:],
        }

    def run_tests(self, target_path: str, filter_expr: str | None = None) -> dict[str, Any]:
        dotnet = self._dotnet_exe()
        p = self._resolve_target(target_path)
        cmd = [dotnet, "test", str(p), "--nologo"]
        if filter_expr:
            cmd.extend(["--filter", filter_expr])
        res = self._run(cmd, cwd=p.parent if p.is_file() else p, timeout=180)
        return {
            "passed": res.returncode == 0,
            "returncode": res.returncode,
            "output": (res.stdout + "\n" + res.stderr).strip()[-4000:],
        }

    def run_project(
        self,
        project_path: str,
        args: list[str] | None = None,
        detached: bool = False,
        timeout_sec: int = 30,
    ) -> dict[str, Any]:
        dotnet = self._dotnet_exe()
        p = self._resolve_target(project_path)
        cwd = p.parent if p.is_file() else p
        cmd = [dotnet, "run", "--project", str(p)]
        if args:
            cmd.append("--")
            cmd.extend(args)
        if detached:
            proc = subprocess.Popen(cmd, cwd=str(cwd))
            return {"launched": True, "pid": proc.pid, "project": str(p)}
        res = self._run(cmd, cwd=cwd, timeout=max(5, int(timeout_sec)))
        return {
            "exited_ok": res.returncode == 0,
            "returncode": res.returncode,
            "stdout": res.stdout.strip()[-4000:],
            "stderr": res.stderr.strip()[-2000:],
        }

    def open_in_visual_studio(self, target_path: str) -> dict[str, Any]:
        devenv = self._devenv_exe()
        if not devenv:
            raise RuntimeError("No se encontro devenv.exe de Visual Studio.")
        p = self._resolve_target(target_path)
        if not p.exists():
            raise FileNotFoundError(f"No existe el archivo o proyecto: {p}")
        proc = subprocess.Popen([devenv, str(p)], cwd=str(p.parent if p.is_file() else p))
        return {"opened": True, "pid": proc.pid, "devenv": devenv, "target": str(p)}
