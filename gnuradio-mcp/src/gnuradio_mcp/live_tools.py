from __future__ import annotations

from typing import Any

from fastmcp import FastMCP
from fastmcp.exceptions import ToolError

from .live_client import LiveGRCClient


def register_live_tools(mcp: FastMCP) -> None:
    client = LiveGRCClient()

    def _safe(fn: Any) -> Any:
        try:
            return fn()
        except ToolError:
            raise
        except Exception as exc:
            raise ToolError(str(exc)) from exc

    @mcp.tool(description="Verifica si GNU Radio Live esta abierto, pestana activa, bloques, conexiones y errores visibles.")
    def live_get_status() -> dict[str, Any]:
        return _safe(client.get_status)

    @mcp.tool(description="Abre GNU Radio Companion en modo Live o abre un .grc en una nueva pestana si ya esta abierto.")
    def live_launch_grc(file_path: str | None = None) -> dict[str, Any]:
        return _safe(lambda: client.launch(file_path=file_path))

    @mcp.tool(description="Crea una pestana en blanco dentro de la ventana abierta de GNU Radio Companion.")
    def live_new_tab() -> dict[str, Any]:
        return _safe(lambda: client.action("new_tab"))

    @mcp.tool(description="Inserta un bloque en tiempo real sobre el lienzo abierto de GNU Radio Companion.")
    def live_add_block(
        block_key: str,
        instance_id: str | None = None,
        x: int = 240,
        y: int = 200,
        params: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        return _safe(
            lambda: client.action(
                "add_block",
                key=block_key,
                id=instance_id,
                coordinate=[int(x), int(y)],
                params=params or {},
            )
        )

    @mcp.tool(description="Actualiza parametros o posicion de un bloque existente en vivo (incluidos options y samp_rate).")
    def live_update_block(
        instance_id: str,
        params: dict[str, Any] | None = None,
        x: int | None = None,
        y: int | None = None,
    ) -> dict[str, Any]:
        coor = [int(x), int(y)] if (x is not None and y is not None) else None
        return _safe(
            lambda: client.action(
                "update_block",
                id=instance_id,
                params=params or {},
                coordinate=coor,
            )
        )

    @mcp.tool(description="Mueve un bloque a coordenadas (x, y) exactas en tiempo real sobre el lienzo.")
    def live_move_block(instance_id: str, x: int, y: int) -> dict[str, Any]:
        return _safe(lambda: client.action("move_block", id=instance_id, x=int(x), y=int(y)))

    @mcp.tool(description="Conecta dos bloques en tiempo real dibujando el cable en el lienzo activo.")
    def live_connect(
        src_block: str,
        sink_block: str,
        src_port: str = "0",
        sink_port: str = "0",
    ) -> dict[str, Any]:
        return _safe(
            lambda: client.action(
                "connect",
                src_block=src_block,
                sink_block=sink_block,
                src_port=str(src_port),
                sink_port=str(sink_port),
            )
        )

    @mcp.tool(description="Desconecta un cable entre dos bloques en vivo.")
    def live_disconnect(
        src_block: str,
        sink_block: str,
        src_port: str = "0",
        sink_port: str = "0",
    ) -> dict[str, Any]:
        return _safe(
            lambda: client.action(
                "disconnect",
                src_block=src_block,
                sink_block=sink_block,
                src_port=str(src_port),
                sink_port=str(sink_port),
            )
        )

    @mcp.tool(description="Elimina un bloque del lienzo activo en tiempo real.")
    def live_remove_block(instance_id: str) -> dict[str, Any]:
        return _safe(lambda: client.action("remove_block", id=instance_id))

    @mcp.tool(description="Limpia el lienzo activo dejando options y opcionalmente samp_rate.")
    def live_clear_canvas(keep_variables: bool = True) -> dict[str, Any]:
        return _safe(lambda: client.action("clear_canvas", keep_variables=keep_variables))

    @mcp.tool(description="Ordena automaticamente todos los bloques del lienzo activo en filas y columnas limpias.")
    def live_auto_layout() -> dict[str, Any]:
        return _safe(lambda: client.action("auto_layout"))

    @mcp.tool(description="Guarda el archivo activo en GNU Radio Companion.")
    def live_save(file_path: str | None = None) -> dict[str, Any]:
        return _safe(lambda: client.action("save", file_path=file_path))

    @mcp.tool(description="Genera el script Python del diagrama activo directamente desde GNU Radio Companion (F5).")
    def live_generate() -> dict[str, Any]:
        return _safe(lambda: client.action("generate"))

    @mcp.tool(description="Ejecuta el diagrama activo directamente desde GNU Radio Companion (F6).")
    def live_execute() -> dict[str, Any]:
        return _safe(lambda: client.action("execute"))

    @mcp.tool(description="Detiene la ejecucion del diagrama activo dentro de GNU Radio Companion.")
    def live_stop() -> dict[str, Any]:
        return _safe(lambda: client.action("kill"))
