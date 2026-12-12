from __future__ import annotations

from typing import Any

from fastmcp import FastMCP
from fastmcp.exceptions import ToolError

from .environment import RadioCondaEnv
from .grc_engine import GRCEngine


def register_tools(mcp: FastMCP, env: RadioCondaEnv, engine: GRCEngine) -> None:
    def _safe(fn: Any) -> Any:
        try:
            return fn()
        except ToolError:
            raise
        except Exception as exc:
            raise ToolError(f"Error en GNU Radio MCP: {exc}") from exc

    @mcp.tool(description="Verifica la instalacion de radioconda, version de GNU Radio, grcc y total de bloques indexados.")
    def get_gnuradio_status() -> dict[str, Any]:
        return _safe(env.get_status)

    @mcp.tool(description="Detecta hardware SDR conectado mediante SoapySDRUtil (HackRF, RTL-SDR, PlutoSDR, etc.).")
    def list_sdr_devices() -> dict[str, Any]:
        return _safe(env.list_sdr_devices)

    @mcp.tool(description="Busca bloques disponibles en el catalogo local de GNU Radio por nombre, ID o categoria.")
    def search_blocks(query: str, limit: int = 25) -> list[dict[str, Any]]:
        return _safe(lambda: env.search_blocks(query, limit))

    @mcp.tool(description="Devuelve parametros, valores por defecto, puertos de entrada/salida y documentacion de un bloque.")
    def get_block_info(block_id: str) -> dict[str, Any]:
        return _safe(lambda: env.get_block_info(block_id))

    @mcp.tool(description="Lista los archivos .grc existentes en la carpeta de flowgraphs.")
    def list_flowgraphs() -> list[dict[str, Any]]:
        return _safe(engine.list_flowgraphs)

    @mcp.tool(description="Crea un nuevo archivo .grc con bloque options y variable samp_rate.")
    def create_flowgraph(
        name: str,
        title: str | None = None,
        samp_rate: float = 32000.0,
        generate_options: str = "qt_gui",
        overwrite: bool = False,
    ) -> dict[str, Any]:
        return _safe(lambda: engine.create_flowgraph(name, title, samp_rate, generate_options, overwrite))

    @mcp.tool(description="Inspecciona un archivo .grc mostrando sus opciones, bloques, parametros y conexiones.")
    def inspect_flowgraph(name: str) -> dict[str, Any]:
        return _safe(lambda: engine.inspect_flowgraph(name))

    @mcp.tool(description="Agrega un bloque a un archivo .grc en las coordenadas (x, y) con los parametros indicados.")
    def add_block(
        flowgraph: str,
        block_id: str,
        instance_name: str,
        parameters: dict[str, Any] | None = None,
        x: int = 240,
        y: int = 200,
    ) -> dict[str, Any]:
        return _safe(lambda: engine.add_block(flowgraph, block_id, instance_name, parameters, x, y))

    @mcp.tool(description="Actualiza parametros o posicion de un bloque existente dentro de un archivo .grc.")
    def update_block(
        flowgraph: str,
        instance_name: str,
        parameters: dict[str, Any] | None = None,
        x: int | None = None,
        y: int | None = None,
    ) -> dict[str, Any]:
        return _safe(lambda: engine.update_block(flowgraph, instance_name, parameters, x, y))

    @mcp.tool(description="Elimina un bloque y sus conexiones asociadas de un archivo .grc.")
    def remove_block(flowgraph: str, instance_name: str) -> dict[str, Any]:
        return _safe(lambda: engine.remove_block(flowgraph, instance_name))

    @mcp.tool(description="Conecta un puerto de salida de un bloque con un puerto de entrada de otro en un archivo .grc.")
    def connect_blocks(
        flowgraph: str,
        src_block: str,
        src_port: str,
        dst_block: str,
        dst_port: str,
    ) -> dict[str, Any]:
        return _safe(lambda: engine.connect_blocks(flowgraph, src_block, src_port, dst_block, dst_port))

    @mcp.tool(description="Elimina una conexion especifica entre dos bloques en un archivo .grc.")
    def disconnect_blocks(
        flowgraph: str,
        src_block: str,
        src_port: str,
        dst_block: str,
        dst_port: str,
    ) -> dict[str, Any]:
        return _safe(lambda: engine.disconnect_blocks(flowgraph, src_block, src_port, dst_block, dst_port))

    @mcp.tool(description="Compila un archivo .grc a Python usando grcc y devuelve la salida de compilacion.")
    def compile_flowgraph(name: str) -> dict[str, Any]:
        return _safe(lambda: engine.compile_flowgraph(name))

    @mcp.tool(description="Abre un archivo .grc en GNU Radio Companion.")
    def open_in_grc(name: str) -> dict[str, Any]:
        return _safe(lambda: engine.open_in_grc(name))

    @mcp.tool(description="Compila y ejecuta un flowgraph .grc usando el interprete Python de radioconda.")
    def run_flowgraph(name: str) -> dict[str, Any]:
        return _safe(lambda: engine.run_flowgraph(name))

    @mcp.tool(description="Detiene la ejecucion de un flowgraph iniciado desde el MCP (o todos si name es None).")
    def stop_flowgraph(name: str | None = None) -> dict[str, Any]:
        return _safe(lambda: engine.stop_flowgraph(name))
