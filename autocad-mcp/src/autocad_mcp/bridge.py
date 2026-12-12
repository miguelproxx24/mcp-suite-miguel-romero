from __future__ import annotations

import logging
import math
import queue
import threading
import time
from typing import Any, Callable

import pythoncom
import pywintypes
import win32com.client
from win32com.client import VARIANT

from .config import LOG_FILE

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(threadName)s %(name)s: %(message)s",
    handlers=[logging.FileHandler(LOG_FILE, encoding="utf-8")],
)
logger = logging.getLogger("autocad_mcp.bridge")

COM_BUSY_HRESULTS = {-2147418111, -2147417846}
BOOLEAN_MAP = {"union": 0, "intersect": 1, "subtract": 2}


def _pt3(pt: list[float] | tuple[float, ...]) -> VARIANT:
    x = float(pt[0]) if len(pt) > 0 else 0.0
    y = float(pt[1]) if len(pt) > 1 else 0.0
    z = float(pt[2]) if len(pt) > 2 else 0.0
    return VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_R8, [x, y, z])


def _arr_r8(values: list[float]) -> VARIANT:
    return VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_R8, [float(v) for v in values])


def _entity_info(ent: Any) -> dict[str, Any]:
    return {
        "handle": str(getattr(ent, "Handle", "")),
        "object_name": str(getattr(ent, "ObjectName", "")),
        "layer": str(getattr(ent, "Layer", "")),
        "color": int(getattr(ent, "Color", 256)),
    }


class AutoCADBridge:
    def __init__(self) -> None:
        self._tasks: queue.Queue[tuple[Callable[[], Any], queue.Queue[tuple[bool, Any]]]] = queue.Queue()
        self._ready = threading.Event()
        self._thread = threading.Thread(target=self._worker, name="AutoCAD-COM-STA", daemon=True)
        self._thread.start()
        self._ready.wait(timeout=10)

    def _worker(self) -> None:
        pythoncom.CoInitialize()
        logger.info("Hilo COM STA inicializado correctamente.")
        self._ready.set()
        try:
            while True:
                fn, res_q = self._tasks.get()
                try:
                    result = self._run_with_retry(fn)
                    res_q.put((True, result))
                except Exception as exc:
                    logger.exception("Error ejecutando tarea COM en AutoCAD")
                    res_q.put((False, exc))
        finally:
            pythoncom.CoUninitialize()
            logger.info("Hilo COM STA finalizado.")

    def _run_with_retry(self, fn: Callable[[], Any], max_retries: int = 5) -> Any:
        for attempt in range(1, max_retries + 1):
            try:
                return fn()
            except pywintypes.com_error as exc:
                hres = exc.hresult
                if hres in COM_BUSY_HRESULTS and attempt < max_retries:
                    logger.warning("AutoCAD ocupado (HRESULT=%s). Reintento %d/%d...", hres, attempt, max_retries)
                    time.sleep(0.4 * attempt)
                    continue
                raise

    def call(self, fn: Callable[[], Any], timeout: float = 60.0) -> Any:
        res_q: queue.Queue[tuple[bool, Any]] = queue.Queue(maxsize=1)
        self._tasks.put((fn, res_q))
        ok, payload = res_q.get(timeout=timeout)
        if not ok:
            raise payload
        return payload

    def _app_and_doc(self) -> tuple[Any, Any, Any]:
        try:
            acad = win32com.client.GetActiveObject("AutoCAD.Application")
        except Exception as exc:
            raise RuntimeError(
                "No se detecto una instancia activa de AutoCAD. "
                "Abre AutoCAD con un dibujo abierto y asegurate de usar el mismo nivel de permisos."
            ) from exc
        if acad.Documents.Count == 0:
            doc = acad.Documents.Add()
        else:
            doc = acad.ActiveDocument
        return acad, doc, doc.ModelSpace

    def _apply_style(self, ent: Any, doc: Any, layer: str | None = None, color: int | None = None) -> None:
        if layer:
            try:
                doc.Layers.Item(layer)
            except Exception:
                doc.Layers.Add(layer)
            ent.Layer = layer
        if color is not None:
            ent.Color = int(color)

    def get_status(self) -> dict[str, Any]:
        def _task() -> dict[str, Any]:
            acad, doc, ms = self._app_and_doc()
            layers = [doc.Layers.Item(i).Name for i in range(doc.Layers.Count)]
            return {
                "connected": True,
                "autocad_version": str(getattr(acad, "Version", "desconocida")),
                "document_name": str(doc.Name),
                "document_path": str(doc.FullName),
                "active_layer": str(doc.ActiveLayer.Name),
                "layer_count": len(layers),
                "layers": layers,
                "entity_count": int(ms.Count),
            }
        return self.call(_task)

    def new_drawing(self, units: str = "mm") -> dict[str, Any]:
        def _task() -> dict[str, Any]:
            acad, _doc, _ms = self._app_and_doc()
            doc = acad.Documents.Add()
            insunits = {"mm": 4, "cm": 5, "m": 6, "in": 1, "ft": 2}.get(units.lower(), 4)
            try:
                doc.SetVariable("INSUNITS", insunits)
            except Exception:
                pass
            return {"created": True, "document_name": str(doc.Name), "units": units, "insunits": insunits}
        return self.call(_task)

    def save_drawing(self, file_path: str | None = None) -> dict[str, Any]:
        def _task() -> dict[str, Any]:
            _acad, doc, _ms = self._app_and_doc()
            if file_path:
                doc.SaveAs(file_path)
            else:
                doc.Save()
            return {"saved": True, "path": str(doc.FullName)}
        return self.call(_task)

    def set_layer(self, name: str, color: int | None = None, set_active: bool = True) -> dict[str, Any]:
        def _task() -> dict[str, Any]:
            _acad, doc, _ms = self._app_and_doc()
            try:
                layer = doc.Layers.Item(name)
                created = False
            except Exception:
                layer = doc.Layers.Add(name)
                created = True
            if color is not None:
                layer.color = int(color)
            if set_active:
                doc.ActiveLayer = layer
            return {
                "name": str(layer.Name),
                "created": created,
                "color": int(layer.color),
                "active": str(doc.ActiveLayer.Name) == str(layer.Name),
            }
        return self.call(_task)

    def draw_line(
        self,
        start: list[float],
        end: list[float],
        layer: str | None = None,
        color: int | None = None,
    ) -> dict[str, Any]:
        def _task() -> dict[str, Any]:
            _acad, doc, ms = self._app_and_doc()
            ent = ms.AddLine(_pt3(start), _pt3(end))
            self._apply_style(ent, doc, layer, color)
            return _entity_info(ent)
        return self.call(_task)

    def draw_circle(
        self,
        center: list[float],
        radius: float,
        layer: str | None = None,
        color: int | None = None,
    ) -> dict[str, Any]:
        def _task() -> dict[str, Any]:
            _acad, doc, ms = self._app_and_doc()
            ent = ms.AddCircle(_pt3(center), float(radius))
            self._apply_style(ent, doc, layer, color)
            return _entity_info(ent)
        return self.call(_task)

    def draw_polyline(
        self,
        points: list[list[float]],
        closed: bool = False,
        layer: str | None = None,
        color: int | None = None,
    ) -> dict[str, Any]:
        def _task() -> dict[str, Any]:
            if len(points) < 2:
                raise ValueError("Se necesitan al menos 2 puntos para una polilinea.")
            _acad, doc, ms = self._app_and_doc()
            flat: list[float] = []
            for p in points:
                flat.extend([float(p[0]), float(p[1])])
            ent = ms.AddLightWeightPolyline(_arr_r8(flat))
            ent.Closed = bool(closed)
            self._apply_style(ent, doc, layer, color)
            return _entity_info(ent)
        return self.call(_task)

    def draw_text(
        self,
        text: str,
        position: list[float],
        height: float = 2.5,
        rotation_deg: float = 0.0,
        layer: str | None = None,
        color: int | None = None,
    ) -> dict[str, Any]:
        def _task() -> dict[str, Any]:
            _acad, doc, ms = self._app_and_doc()
            ent = ms.AddText(str(text), _pt3(position), float(height))
            if rotation_deg:
                ent.Rotation = math.radians(float(rotation_deg))
            self._apply_style(ent, doc, layer, color)
            return _entity_info(ent)
        return self.call(_task)

    def create_box(
        self,
        center: list[float],
        length: float,
        width: float,
        height: float,
        layer: str | None = None,
        color: int | None = None,
    ) -> dict[str, Any]:
        def _task() -> dict[str, Any]:
            _acad, doc, ms = self._app_and_doc()
            ent = ms.AddBox(_pt3(center), float(length), float(width), float(height))
            self._apply_style(ent, doc, layer, color)
            return _entity_info(ent)
        return self.call(_task)

    def create_cylinder(
        self,
        center: list[float],
        radius: float,
        height: float,
        axis: str = "Z",
        layer: str | None = None,
        color: int | None = None,
    ) -> dict[str, Any]:
        def _task() -> dict[str, Any]:
            _acad, doc, ms = self._app_and_doc()
            cx = float(center[0])
            cy = float(center[1])
            cz = float(center[2]) if len(center) > 2 else 0.0
            ent = ms.AddCylinder(_pt3([cx, cy, cz]), float(radius), float(height))
            ax = axis.strip().upper()
            if ax == "X":
                ent.Rotate3D(_pt3([cx, cy, cz]), _pt3([cx, cy + 1.0, cz]), math.pi / 2.0)
            elif ax == "Y":
                ent.Rotate3D(_pt3([cx, cy, cz]), _pt3([cx + 1.0, cy, cz]), math.pi / 2.0)
            self._apply_style(ent, doc, layer, color)
            return _entity_info(ent)
        return self.call(_task)

    def create_sphere(
        self,
        center: list[float],
        radius: float,
        layer: str | None = None,
        color: int | None = None,
    ) -> dict[str, Any]:
        def _task() -> dict[str, Any]:
            _acad, doc, ms = self._app_and_doc()
            ent = ms.AddSphere(_pt3(center), float(radius))
            self._apply_style(ent, doc, layer, color)
            return _entity_info(ent)
        return self.call(_task)

    def create_cone(
        self,
        center: list[float],
        base_radius: float,
        height: float,
        layer: str | None = None,
        color: int | None = None,
    ) -> dict[str, Any]:
        def _task() -> dict[str, Any]:
            _acad, doc, ms = self._app_and_doc()
            ent = ms.AddCone(_pt3(center), float(base_radius), float(height))
            self._apply_style(ent, doc, layer, color)
            return _entity_info(ent)
        return self.call(_task)

    def create_torus(
        self,
        center: list[float],
        torus_radius: float,
        tube_radius: float,
        layer: str | None = None,
        color: int | None = None,
    ) -> dict[str, Any]:
        def _task() -> dict[str, Any]:
            _acad, doc, ms = self._app_and_doc()
            ent = ms.AddTorus(_pt3(center), float(torus_radius), float(tube_radius))
            self._apply_style(ent, doc, layer, color)
            return _entity_info(ent)
        return self.call(_task)

    def boolean_operation(self, target_handle: str, tool_handle: str, operation: str = "subtract") -> dict[str, Any]:
        def _task() -> dict[str, Any]:
            op_key = operation.strip().lower()
            if op_key not in BOOLEAN_MAP:
                raise ValueError("Operacion invalida. Usa 'union', 'subtract' o 'intersect'.")
            _acad, doc, _ms = self._app_and_doc()
            target = doc.HandleToObject(target_handle)
            tool = doc.HandleToObject(tool_handle)
            target.Boolean(BOOLEAN_MAP[op_key], tool)
            return {"ok": True, "operation": op_key, "result_entity": _entity_info(target)}
        return self.call(_task)

    def transform_entity(
        self,
        handle: str,
        move_delta: list[float] | None = None,
        rotate_axis: str | None = None,
        rotate_deg: float = 0.0,
        rotate_origin: list[float] | None = None,
        layer: str | None = None,
        color: int | None = None,
    ) -> dict[str, Any]:
        def _task() -> dict[str, Any]:
            _acad, doc, _ms = self._app_and_doc()
            ent = doc.HandleToObject(handle)
            if move_delta:
                ent.Move(_pt3([0.0, 0.0, 0.0]), _pt3(move_delta))
            if rotate_axis and rotate_deg:
                ox, oy, oz = (
                    float(rotate_origin[0]),
                    float(rotate_origin[1]),
                    float(rotate_origin[2]) if len(rotate_origin) > 2 else 0.0,
                ) if rotate_origin else (0.0, 0.0, 0.0)
                ax = rotate_axis.strip().upper()
                p2 = {
                    "X": [ox + 1.0, oy, oz],
                    "Y": [ox, oy + 1.0, oz],
                    "Z": [ox, oy, oz + 1.0],
                }.get(ax)
                if not p2:
                    raise ValueError("rotate_axis debe ser 'X', 'Y' o 'Z'.")
                ent.Rotate3D(_pt3([ox, oy, oz]), _pt3(p2), math.radians(float(rotate_deg)))
            self._apply_style(ent, doc, layer, color)
            return _entity_info(ent)
        return self.call(_task)

    def list_entities(self, limit: int = 100) -> dict[str, Any]:
        def _task() -> dict[str, Any]:
            _acad, _doc, ms = self._app_and_doc()
            total = int(ms.Count)
            items = [_entity_info(ms.Item(i)) for i in range(min(total, max(1, int(limit))))]
            return {"total": total, "returned": len(items), "entities": items}
        return self.call(_task)

    def delete_entity(self, handle: str | None = None, clear_all: bool = False) -> dict[str, Any]:
        def _task() -> dict[str, Any]:
            _acad, doc, ms = self._app_and_doc()
            if clear_all:
                count = int(ms.Count)
                for i in range(count - 1, -1, -1):
                    try:
                        ms.Item(i).Delete()
                    except Exception:
                        pass
                return {"cleared_all": True, "deleted_count": count}
            if not handle:
                raise ValueError("Indica un 'handle' o establece clear_all=True.")
            ent = doc.HandleToObject(handle)
            ent.Delete()
            return {"deleted": True, "handle": handle}
        return self.call(_task)

    def set_view(
        self,
        view: str = "se_iso",
        visual_style: str | None = None,
        zoom_extents: bool = True,
    ) -> dict[str, Any]:
        def _task() -> dict[str, Any]:
            acad, doc, _ms = self._app_and_doc()
            view_map = {
                "top": "_TOP",
                "bottom": "_BOTTOM",
                "front": "_FRONT",
                "back": "_BACK",
                "left": "_LEFT",
                "right": "_RIGHT",
                "se_iso": "_SEISO",
                "sw_iso": "_SWISO",
                "ne_iso": "_NEISO",
                "nw_iso": "_NWISO",
            }
            v_cmd = view_map.get(view.strip().lower())
            if v_cmd:
                doc.SendCommand(f"_-VIEW {v_cmd}\n")

            if visual_style:
                vs_map = {
                    "2dwireframe": "_2dwireframe",
                    "wireframe": "_Wireframe",
                    "hidden": "_Hidden",
                    "conceptual": "_Conceptual",
                    "realistic": "_Realistic",
                    "shaded": "_Shaded",
                    "shaded_edges": "_ShadedWithEdges",
                }
                vs_cmd = vs_map.get(visual_style.strip().lower(), visual_style)
                doc.SendCommand(f"_-VSCURRENT {vs_cmd}\n")

            if zoom_extents:
                try:
                    acad.ZoomExtents()
                except Exception:
                    doc.SendCommand("_ZOOM _E\n")

            return {"ok": True, "view": view, "visual_style": visual_style, "zoom_extents": zoom_extents}
        return self.call(_task)

    def send_command(self, command: str) -> dict[str, Any]:
        def _task() -> dict[str, Any]:
            _acad, doc, _ms = self._app_and_doc()
            cmd = command if command.endswith(("\n", " ")) else (command + "\n")
            doc.SendCommand(cmd)
            return {"sent": True, "command": command}
        return self.call(_task)
