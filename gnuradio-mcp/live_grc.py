from __future__ import annotations

import json
import os
import sys
import threading
import traceback
from collections import defaultdict, deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

PROJECT_DIR = Path(__file__).resolve().parent
LOG_FILE = PROJECT_DIR / "logs" / "live_grc.log"
LOG_FILE.parent.mkdir(parents=True, exist_ok=True)


def _log(msg: str) -> None:
    with LOG_FILE.open("a", encoding="utf-8") as f:
        f.write(msg + "\n")


if sys.stdout is None or sys.stderr is None:
    _log_stream = LOG_FILE.open("a", encoding="utf-8")
    if sys.stdout is None:
        sys.stdout = _log_stream
    if sys.stderr is None:
        sys.stderr = _log_stream

RADIOCONDA = Path(os.environ.get("RADIOCONDA_DIR", str(Path.home() / "radioconda")))
os.environ.setdefault("CONDA_PREFIX", str(RADIOCONDA))
os.environ.setdefault("GTK_DATA_PREFIX", str(RADIOCONDA / "Library"))

typelib_dir = RADIOCONDA / "Library" / "lib" / "girepository-1.0"
if typelib_dir.exists():
    os.environ["GI_TYPELIB_PATH"] = str(typelib_dir)

share_dir = RADIOCONDA / "Library" / "share"
if share_dir.exists():
    os.environ["XDG_DATA_DIRS"] = str(share_dir)

pixbuf_cache = RADIOCONDA / "Library" / "lib" / "gdk-pixbuf-2.0" / "2.10.0" / "loaders.cache"
if pixbuf_cache.exists():
    os.environ.setdefault("GDK_PIXBUF_MODULE_FILE", str(pixbuf_cache))

for sub in ("", r"Library\bin", r"Library\mingw-w64\bin", r"Library\usr\bin", "Scripts"):
    p = RADIOCONDA / sub if sub else RADIOCONDA
    if p.exists():
        os.environ["PATH"] = str(p) + os.pathsep + os.environ.get("PATH", "")
        if hasattr(os, "add_dll_directory"):
            try:
                os.add_dll_directory(str(p))
            except OSError:
                pass

try:
    import gi

    gi.require_version("Gtk", "3.0")
    from gi.repository import GLib, Gtk

    from gnuradio.grc import main as grc_main
except Exception:
    _log("=== ERROR EN IMPORTS ===")
    _log(traceback.format_exc())
    raise

BRIDGE_HOST = "127.0.0.1"
BRIDGE_PORT = int(os.environ.get("GRC_LIVE_PORT", "8769"))


def run_on_gtk(fn: Any, timeout: float = 15.0) -> Any:
    done = threading.Event()
    box: dict[str, Any] = {}

    def _wrapper() -> bool:
        try:
            box["result"] = fn()
        except Exception as exc:
            box["error"] = f"{type(exc).__name__}: {exc}"
        finally:
            done.set()
        return False

    GLib.idle_add(_wrapper)
    if not done.wait(timeout):
        raise TimeoutError("GNU Radio Companion no respondio a tiempo en el hilo GTK.")
    if "error" in box:
        raise RuntimeError(box["error"])
    return box.get("result")


def _get_app_win_page() -> tuple[Any, Any, Any]:
    app = Gtk.Application.get_default()
    win = getattr(app, "main_window", None) if app is not None else None
    if win is None and app is not None and hasattr(app, "get_active_window"):
        win = app.get_active_window()
    if win is None:
        for w in Gtk.Window.list_toplevels():
            if hasattr(w, "current_page"):
                win = w
                break
    if win is None:
        raise RuntimeError("No hay ventana principal activa en GNU Radio Companion.")
    page = getattr(win, "current_page", None)
    return app, win, page


def _list_tabs(win: Any, active_page: Any) -> list[dict[str, Any]]:
    tabs: list[dict[str, Any]] = []
    notebook = getattr(win, "notebook", None)
    if notebook is not None and hasattr(notebook, "get_n_pages"):
        for idx in range(notebook.get_n_pages()):
            p = notebook.get_nth_page(idx)
            tabs.append(
                {
                    "index": idx,
                    "file_path": getattr(p, "file_path", None) or "(sin guardar)",
                    "active": p is active_page,
                    "saved": bool(getattr(p, "saved", True)),
                }
            )
    elif hasattr(win, "get_pages"):
        for idx, p in enumerate(win.get_pages()):
            tabs.append(
                {
                    "index": idx,
                    "file_path": getattr(p, "file_path", None) or "(sin guardar)",
                    "active": p is active_page,
                    "saved": bool(getattr(p, "saved", True)),
                }
            )
    return tabs


def _sync_toolbar_actions(win: Any, page: Any) -> None:
    fg = page.flow_graph
    is_valid = bool(fg.is_valid()) if hasattr(fg, "is_valid") else True
    is_running = getattr(page, "process", None) is not None
    try:
        from gnuradio.grc.gui import Actions

        if hasattr(Actions.FLOW_GRAPH_GEN, "set_enabled"):
            Actions.FLOW_GRAPH_GEN.set_enabled(is_valid)
        if hasattr(Actions.FLOW_GRAPH_EXEC, "set_enabled"):
            Actions.FLOW_GRAPH_EXEC.set_enabled(is_valid and not is_running)
        if hasattr(Actions.FLOW_GRAPH_KILL, "set_enabled"):
            Actions.FLOW_GRAPH_KILL.set_enabled(is_running)
    except Exception:
        pass
    for obj in (win, Gtk.Application.get_default()):
        if obj is not None and hasattr(obj, "update_exec_stop"):
            try:
                obj.update_exec_stop()
            except Exception:
                pass


def _refresh_canvas(win: Any, page: Any, save_undo: bool = True) -> None:
    fg = page.flow_graph
    fg.rewrite()
    fg.validate()
    if hasattr(fg, "update"):
        fg.update()
    if save_undo and hasattr(page, "state_cache"):
        try:
            page.state_cache.save_new_state(fg.export_data())
        except Exception:
            pass
    if hasattr(page, "saved"):
        page.saved = False
    if hasattr(page, "drawing_area") and page.drawing_area is not None:
        page.drawing_area.queue_draw()
    if hasattr(win, "update"):
        try:
            win.update()
        except Exception:
            pass
    if hasattr(win, "update_pages"):
        try:
            win.update_pages()
        except Exception:
            pass
    _sync_toolbar_actions(win, page)


def _find_block(fg: Any, block_id: str) -> Any:
    for b in fg.blocks:
        if b.name == block_id:
            return b
    raise ValueError(f"No existe el bloque '{block_id}' en el lienzo activo.")


def _get_status() -> dict[str, Any]:
    _app, win, page = _get_app_win_page()
    tabs = _list_tabs(win, page)
    if page is None:
        return {"live": True, "has_active_page": False, "tabs": tabs}

    fg = page.flow_graph
    blocks = []
    errors = []
    for b in fg.blocks:
        b_errs = list(b.get_error_messages()) if hasattr(b, "get_error_messages") else []
        if b_errs:
            errors.append({"block": b.name, "messages": b_errs})
        params_summary = {}
        for pk, pv in getattr(b, "params", {}).items():
            try:
                params_summary[pk] = pv.get_value()
            except Exception:
                pass
        blocks.append(
            {
                "id": b.name,
                "key": b.key,
                "coordinate": list(getattr(b, "coordinate", (0, 0))),
                "valid": bool(b.is_valid()) if hasattr(b, "is_valid") else True,
                "params": params_summary,
            }
        )

    connections = []
    for c in getattr(fg, "connections", []):
        connections.append(
            {
                "src_block": c.source_block.name,
                "src_port": str(c.source_port.key),
                "sink_block": c.sink_block.name,
                "sink_port": str(c.sink_port.key),
            }
        )

    fg_errs = list(fg.get_error_messages()) if hasattr(fg, "get_error_messages") else []

    return {
        "live": True,
        "has_active_page": True,
        "active_file": getattr(page, "file_path", None) or "(sin guardar)",
        "saved": bool(getattr(page, "saved", True)),
        "tabs": tabs,
        "block_count": len(blocks),
        "connection_count": len(connections),
        "blocks": blocks,
        "connections": connections,
        "errors": errors,
        "flowgraph_errors": fg_errs,
    }


def _auto_layout(fg: Any) -> dict[str, list[int]]:
    top_blocks = []
    graph_blocks = []
    for b in fg.blocks:
        if b.key == "options":
            b.coordinate = (8, 8)
        elif b.key.startswith("variable") or b.key in ("parameter", "import"):
            top_blocks.append(b)
        else:
            graph_blocks.append(b)

    for idx, b in enumerate(top_blocks):
        b.coordinate = (184 + idx * 176, 8)

    in_deg: dict[str, int] = {b.name: 0 for b in graph_blocks}
    adj: dict[str, list[str]] = defaultdict(list)
    names = set(in_deg.keys())
    for c in getattr(fg, "connections", []):
        u, v = c.source_block.name, c.sink_block.name
        if u in names and v in names and v not in adj[u]:
            adj[u].append(v)
            in_deg[v] += 1

    level: dict[str, int] = {}
    q = deque([n for n, d in in_deg.items() if d == 0])
    for n in q:
        level[n] = 0
    while q:
        u = q.popleft()
        for v in adj[u]:
            level[v] = max(level.get(v, 0), level[u] + 1)
            in_deg[v] -= 1
            if in_deg[v] == 0:
                q.append(v)

    by_col: dict[int, list[Any]] = defaultdict(list)
    for b in graph_blocks:
        by_col[level.get(b.name, 0)].append(b)

    placed: dict[str, list[int]] = {}
    for col in sorted(by_col.keys()):
        for row, b in enumerate(by_col[col]):
            x = 48 + col * 264
            y = 160 + row * 152
            b.coordinate = (x, y)
            placed[b.name] = [x, y]
    return placed


def _handle_action(payload: dict[str, Any]) -> dict[str, Any]:
    action = payload.get("action", "")
    _app, win, page = _get_app_win_page()

    if action == "new_tab":
        win.new_page("", show=True)
        return {"ok": True, "action": "new_tab"}

    if action == "open_file":
        fpath = str(payload["file_path"])
        win.new_page(fpath, show=True)
        return {"ok": True, "opened": fpath}

    if page is None:
        raise RuntimeError("No hay ningun archivo o pestana activa en GNU Radio Companion.")
    fg = page.flow_graph

    if action == "add_block":
        key = payload["key"]
        coor = tuple(payload.get("coordinate", [240, 200]))
        block_id = fg.add_new_block(key, coor=coor)
        block = _find_block(fg, block_id)
        if payload.get("id") and payload["id"] != block_id:
            if "id" in block.params:
                block.params["id"].set_value(str(payload["id"]))
        for k, v in (payload.get("params") or {}).items():
            if k in block.params:
                block.params[k].set_value(str(v))
        _refresh_canvas(win, page)
        errs = list(block.get_error_messages()) if hasattr(block, "get_error_messages") else []
        return {
            "ok": True,
            "id": block.name,
            "key": block.key,
            "coordinate": list(block.coordinate),
            "valid": block.is_valid(),
            "errors": errs,
        }

    if action == "update_block":
        block = _find_block(fg, payload["id"])
        for k, v in (payload.get("params") or {}).items():
            if k in block.params:
                block.params[k].set_value(str(v))
        if payload.get("coordinate"):
            block.coordinate = tuple(int(c) for c in payload["coordinate"])
        _refresh_canvas(win, page)
        errs = list(block.get_error_messages()) if hasattr(block, "get_error_messages") else []
        return {"ok": True, "id": block.name, "valid": block.is_valid(), "errors": errs}

    if action == "move_block":
        block = _find_block(fg, payload["id"])
        block.coordinate = (int(payload["x"]), int(payload["y"]))
        _refresh_canvas(win, page)
        return {"ok": True, "id": block.name, "coordinate": list(block.coordinate)}

    if action == "connect":
        src = _find_block(fg, payload["src_block"])
        sink = _find_block(fg, payload["sink_block"])
        src_port = src.get_source(str(payload.get("src_port", "0")))
        sink_port = sink.get_sink(str(payload.get("sink_port", "0")))
        fg.connect(src_port, sink_port)
        _refresh_canvas(win, page)
        return {"ok": True, "connected": [f"{src.name}:{src_port.key}", f"{sink.name}:{sink_port.key}"]}

    if action == "disconnect":
        src_id = payload["src_block"]
        sink_id = payload["sink_block"]
        src_port = str(payload.get("src_port", "0"))
        sink_port = str(payload.get("sink_port", "0"))
        removed = 0
        for c in list(getattr(fg, "connections", [])):
            if (
                c.source_block.name == src_id
                and c.sink_block.name == sink_id
                and str(c.source_port.key) == src_port
                and str(c.sink_port.key) == sink_port
            ):
                fg.remove_element(c)
                removed += 1
        _refresh_canvas(win, page)
        return {"ok": True, "removed_connections": removed}

    if action == "remove_block":
        block = _find_block(fg, payload["id"])
        fg.remove_element(block)
        _refresh_canvas(win, page)
        return {"ok": True, "removed": payload["id"]}

    if action == "clear_canvas":
        keep_vars = bool(payload.get("keep_variables", True))
        removed = []
        for b in list(fg.blocks):
            if b.key == "options":
                continue
            if keep_vars and b.name == "samp_rate":
                continue
            fg.remove_element(b)
            removed.append(b.name)
        _refresh_canvas(win, page)
        return {"ok": True, "removed": removed}

    if action == "auto_layout":
        placed = _auto_layout(fg)
        _refresh_canvas(win, page)
        return {"ok": True, "placed": placed}

    if action == "save":
        target = payload.get("file_path") or getattr(page, "file_path", None)
        if not target:
            raise ValueError("La pestana activa aun no tiene ruta. Pasa 'file_path' para guardarla.")
        target_path = Path(str(target))
        target_path.parent.mkdir(parents=True, exist_ok=True)
        page.file_path = str(target_path)
        fg.parent.save_flow_graph(str(target_path), fg)
        page.saved = True
        if hasattr(win, "update_pages"):
            try:
                win.update_pages()
            except Exception:
                pass
        if hasattr(win, "update"):
            win.update()
        _sync_toolbar_actions(win, page)
        return {"ok": True, "saved_to": str(target_path)}

    if action in ("generate", "execute", "kill"):
        from gnuradio.grc.gui import Actions

        if action in ("generate", "execute"):
            fg.rewrite()
            fg.validate()
            if hasattr(fg, "is_valid") and not fg.is_valid():
                errs = list(fg.get_error_messages()) if hasattr(fg, "get_error_messages") else []
                raise RuntimeError(f"El flowgraph tiene errores y no puede ejecutarse: {errs}")
            _sync_toolbar_actions(win, page)
            if action == "generate" and hasattr(Actions.FLOW_GRAPH_GEN, "set_enabled"):
                Actions.FLOW_GRAPH_GEN.set_enabled(True)
            if action == "execute" and hasattr(Actions.FLOW_GRAPH_EXEC, "set_enabled"):
                Actions.FLOW_GRAPH_EXEC.set_enabled(True)

        act_map = {
            "generate": Actions.FLOW_GRAPH_GEN,
            "execute": Actions.FLOW_GRAPH_EXEC,
            "kill": Actions.FLOW_GRAPH_KILL,
        }
        act_map[action]()
        _sync_toolbar_actions(win, page)
        return {"ok": True, "triggered": action}

    raise ValueError(f"Accion no soportada: {action}")


class BridgeHandler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:
        return

    def _send(self, code: int, data: dict[str, Any]) -> None:
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        if self.path == "/status":
            try:
                self._send(200, run_on_gtk(_get_status))
            except Exception as exc:
                self._send(500, {"live": False, "error": str(exc)})
            return
        self._send(404, {"error": "Not found"})

    def do_POST(self) -> None:
        if self.path == "/action":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length else "{}"
            try:
                payload = json.loads(raw)
                self._send(200, run_on_gtk(lambda: _handle_action(payload)))
            except Exception as exc:
                self._send(400, {"ok": False, "error": str(exc)})
            return
        self._send(404, {"error": "Not found"})


def start_bridge() -> None:
    server = ThreadingHTTPServer((BRIDGE_HOST, BRIDGE_PORT), BridgeHandler)
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    _log(f"Bridge HTTP iniciado en http://{BRIDGE_HOST}:{BRIDGE_PORT}")


if __name__ == "__main__":
    try:
        start_bridge()
        grc_main.main()
    except Exception:
        _log("=== ERROR EN MAIN ===")
        _log(traceback.format_exc())
        raise
