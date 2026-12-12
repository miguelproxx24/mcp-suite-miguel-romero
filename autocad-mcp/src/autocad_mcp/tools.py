from __future__ import annotations

from typing import Any

from fastmcp import FastMCP
from fastmcp.exceptions import ToolError

from .bridge import AutoCADBridge


def register_tools(mcp: FastMCP, bridge: AutoCADBridge) -> None:
    def _safe(fn: Any) -> Any:
        try:
            return fn()
        except ToolError:
            raise
        except Exception as exc:
            raise ToolError(f"Error en AutoCAD MCP: {exc}") from exc

    @mcp.tool(description="Verifica conexion con AutoCAD, version, documento activo, capas y total de entidades.")
    def get_autocad_status() -> dict[str, Any]:
        return _safe(bridge.get_status)

    @mcp.tool(description="Crea un dibujo nuevo en AutoCAD y configura unidades ('mm', 'cm', 'm', 'in', 'ft').")
    def new_drawing(units: str = "mm") -> dict[str, Any]:
        return _safe(lambda: bridge.new_drawing(units))

    @mcp.tool(description="Guarda el dibujo activo; pasa file_path con extension .dwg para Guardar Como.")
    def save_drawing(file_path: str | None = None) -> dict[str, Any]:
        return _safe(lambda: bridge.save_drawing(file_path))

    @mcp.tool(description="Crea o actualiza una capa con color ACI y opcionalmente la establece como activa.")
    def set_layer(name: str, color: int | None = None, set_active: bool = True) -> dict[str, Any]:
        return _safe(lambda: bridge.set_layer(name, color, set_active))

    @mcp.tool(description="Dibuja una linea 2D o 3D desde start=[x1,y1,z1] hasta end=[x2,y2,z2].")
    def draw_line(
        start: list[float],
        end: list[float],
        layer: str | None = None,
        color: int | None = None,
    ) -> dict[str, Any]:
        return _safe(lambda: bridge.draw_line(start, end, layer, color))

    @mcp.tool(description="Dibuja un circulo 2D o 3D con centro [x,y,z] y radio.")
    def draw_circle(
        center: list[float],
        radius: float,
        layer: str | None = None,
        color: int | None = None,
    ) -> dict[str, Any]:
        return _safe(lambda: bridge.draw_circle(center, radius, layer, color))

    @mcp.tool(description="Dibuja una polilinea 2D a partir de una lista de puntos [[x,y], ...].")
    def draw_polyline(
        points: list[list[float]],
        closed: bool = False,
        layer: str | None = None,
        color: int | None = None,
    ) -> dict[str, Any]:
        return _safe(lambda: bridge.draw_polyline(points, closed, layer, color))

    @mcp.tool(description="Inserta texto en el dibujo en position=[x,y,z] con altura y rotacion opcional.")
    def draw_text(
        text: str,
        position: list[float],
        height: float = 2.5,
        rotation_deg: float = 0.0,
        layer: str | None = None,
        color: int | None = None,
    ) -> dict[str, Any]:
        return _safe(lambda: bridge.draw_text(text, position, height, rotation_deg, layer, color))

    @mcp.tool(description="Crea un solido 3D tipo caja centrado en [x,y,z] con length (X), width (Y) y height (Z).")
    def create_box(
        center: list[float],
        length: float,
        width: float,
        height: float,
        layer: str | None = None,
        color: int | None = None,
    ) -> dict[str, Any]:
        return _safe(lambda: bridge.create_box(center, length, width, height, layer, color))

    @mcp.tool(description="Crea un cilindro 3D centrado en [x,y,z], radio, altura y eje ('Z', 'X' o 'Y').")
    def create_cylinder(
        center: list[float],
        radius: float,
        height: float,
        axis: str = "Z",
        layer: str | None = None,
        color: int | None = None,
    ) -> dict[str, Any]:
        return _safe(lambda: bridge.create_cylinder(center, radius, height, axis, layer, color))

    @mcp.tool(description="Crea una esfera 3D centrada en [x,y,z] con el radio indicado.")
    def create_sphere(
        center: list[float],
        radius: float,
        layer: str | None = None,
        color: int | None = None,
    ) -> dict[str, Any]:
        return _safe(lambda: bridge.create_sphere(center, radius, layer, color))

    @mcp.tool(description="Crea un cono 3D centrado en [x,y,z] con radio de base y altura.")
    def create_cone(
        center: list[float],
        base_radius: float,
        height: float,
        layer: str | None = None,
        color: int | None = None,
    ) -> dict[str, Any]:
        return _safe(lambda: bridge.create_cone(center, base_radius, height, layer, color))

    @mcp.tool(description="Crea un toroide 3D centrado en [x,y,z] con torus_radius y tube_radius.")
    def create_torus(
        center: list[float],
        torus_radius: float,
        tube_radius: float,
        layer: str | None = None,
        color: int | None = None,
    ) -> dict[str, Any]:
        return _safe(lambda: bridge.create_torus(center, torus_radius, tube_radius, layer, color))

    @mcp.tool(description="Ejecuta una operacion booleana 3D ('union', 'subtract' o 'intersect') usando handles.")
    def boolean_operation(target_handle: str, tool_handle: str, operation: str = "subtract") -> dict[str, Any]:
        return _safe(lambda: bridge.boolean_operation(target_handle, tool_handle, operation))

    @mcp.tool(description="Mueve, rota en 3D (eje X/Y/Z) o cambia capa/color de una entidad por handle.")
    def transform_entity(
        handle: str,
        move_delta: list[float] | None = None,
        rotate_axis: str | None = None,
        rotate_deg: float = 0.0,
        rotate_origin: list[float] | None = None,
        layer: str | None = None,
        color: int | None = None,
    ) -> dict[str, Any]:
        return _safe(
            lambda: bridge.transform_entity(handle, move_delta, rotate_axis, rotate_deg, rotate_origin, layer, color)
        )

    @mcp.tool(description="Lista handles, tipos y capas de las entidades actuales del ModelSpace.")
    def list_entities(limit: int = 100) -> dict[str, Any]:
        return _safe(lambda: bridge.list_entities(limit))

    @mcp.tool(description="Elimina una entidad por handle o limpia todo el dibujo con clear_all=True.")
    def delete_entity(handle: str | None = None, clear_all: bool = False) -> dict[str, Any]:
        return _safe(lambda: bridge.delete_entity(handle, clear_all))

    @mcp.tool(description="Cambia vista ('top', 'front', 'se_iso', etc.), estilo visual y ejecuta Zoom Extents.")
    def set_view(
        view: str = "se_iso",
        visual_style: str | None = None,
        zoom_extents: bool = True,
    ) -> dict[str, Any]:
        return _safe(lambda: bridge.set_view(view, visual_style, zoom_extents))

    @mcp.tool(description="Envia un comando nativo a la linea de comandos de AutoCAD.")
    def send_command(command: str) -> dict[str, Any]:
        return _safe(lambda: bridge.send_command(command))
