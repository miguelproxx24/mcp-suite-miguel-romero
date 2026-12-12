from __future__ import annotations

from typing import Any

from fastmcp import FastMCP
from fastmcp.exceptions import ToolError

from .vs_engine import VisualStudioEngine


def register_tools(mcp: FastMCP, engine: VisualStudioEngine) -> None:
    def _safe(fn: Any) -> Any:
        try:
            return fn()
        except ToolError:
            raise
        except Exception as exc:
            raise ToolError(f"Error en Visual Studio MCP: {exc}") from exc

    @mcp.tool(description="Verifica Visual Studio Community 2026, MSBuild, devenv.exe y versiones de .NET SDK instaladas.")
    def get_visualstudio_status() -> dict[str, Any]:
        return _safe(engine.get_status)

    @mcp.tool(description="Lista plantillas disponibles de dotnet new (opcionalmente filtradas por texto).")
    def list_templates(filter_text: str | None = None) -> dict[str, Any]:
        return _safe(lambda: engine.list_templates(filter_text))

    @mcp.tool(description="Lista soluciones y proyectos existentes en el directorio de workspaces.")
    def list_workspaces() -> list[dict[str, Any]]:
        return _safe(engine.list_workspaces)

    @mcp.tool(description="Crea una nueva solucion .sln en Visual Studio / .NET.")
    def create_solution(name: str, directory: str | None = None) -> dict[str, Any]:
        return _safe(lambda: engine.create_solution(name, directory))

    @mcp.tool(description="Crea un proyecto .NET (C# o VB, console, winforms, wpf, webapi, classlib) y lo vincula a una solucion.")
    def create_project(
        name: str,
        template: str = "console",
        language: str = "C#",
        framework: str | None = None,
        solution_path: str | None = None,
        output_dir: str | None = None,
    ) -> dict[str, Any]:
        return _safe(lambda: engine.create_project(name, template, language, framework, solution_path, output_dir))

    @mcp.tool(description="Inspecciona un archivo .csproj o .vbproj devolviendo SDK, propiedades, paquetes NuGet y referencias.")
    def inspect_project(project_path: str) -> dict[str, Any]:
        return _safe(lambda: engine.inspect_project(project_path))

    @mcp.tool(description="Lista los archivos fuente dentro de un proyecto o solucion excluyendo bin, obj y .vs.")
    def list_project_files(directory: str, max_files: int = 200) -> dict[str, Any]:
        return _safe(lambda: engine.list_project_files(directory, max_files))

    @mcp.tool(description="Lee un archivo fuente con numeracion de lineas y rango opcional.")
    def read_source_file(file_path: str, start_line: int = 1, end_line: int | None = None) -> dict[str, Any]:
        return _safe(lambda: engine.read_source_file(file_path, start_line, end_line))

    @mcp.tool(description="Crea o sobrescribe un archivo fuente (.cs, .vb, .xaml, .json, .csproj) dentro del proyecto.")
    def write_source_file(file_path: str, content: str) -> dict[str, Any]:
        return _safe(lambda: engine.write_source_file(file_path, content))

    @mcp.tool(description="Elimina un archivo fuente especifico dentro del proyecto.")
    def delete_source_file(file_path: str) -> dict[str, Any]:
        return _safe(lambda: engine.delete_source_file(file_path))

    @mcp.tool(description="Agrega ('add') o elimina ('remove') un paquete NuGet en un proyecto .NET.")
    def manage_nuget_package(
        project_path: str,
        package_name: str,
        action: str = "add",
        version: str | None = None,
    ) -> dict[str, Any]:
        return _safe(lambda: engine.manage_nuget_package(project_path, package_name, action, version))

    @mcp.tool(description="Restaura las dependencias NuGet de un proyecto o solucion mediante dotnet restore.")
    def restore_dependencies(target_path: str) -> dict[str, Any]:
        return _safe(lambda: engine.restore_dependencies(target_path))

    @mcp.tool(description="Compila una solucion o proyecto con dotnet build o MSBuild y devuelve errores y advertencias estructurados.")
    def build_project(
        target_path: str,
        configuration: str = "Debug",
        use_msbuild: bool = False,
    ) -> dict[str, Any]:
        return _safe(lambda: engine.build_project(target_path, configuration, use_msbuild))

    @mcp.tool(description="Ejecuta pruebas unitarias de un proyecto o solucion con dotnet test.")
    def run_tests(target_path: str, filter_expr: str | None = None) -> dict[str, Any]:
        return _safe(lambda: engine.run_tests(target_path, filter_expr))

    @mcp.tool(description="Ejecuta un proyecto .NET (en modo captura para consola o detached=True para aplicaciones de escritorio).")
    def run_project(
        project_path: str,
        args: list[str] | None = None,
        detached: bool = False,
        timeout_sec: int = 30,
    ) -> dict[str, Any]:
        return _safe(lambda: engine.run_project(project_path, args, detached, timeout_sec))

    @mcp.tool(description="Abre una solucion, proyecto o archivo directamente en Visual Studio (devenv.exe).")
    def open_in_visual_studio(target_path: str) -> dict[str, Any]:
        return _safe(lambda: engine.open_in_visual_studio(target_path))
