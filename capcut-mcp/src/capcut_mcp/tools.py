from __future__ import annotations

from typing import Any

from fastmcp import FastMCP
from fastmcp.exceptions import ToolError

from .capcut_app import CapCutAppController
from .draft_engine import CapCutDraftEngine
from .media_probe import probe_media_file


def register_tools(mcp: FastMCP, app_ctrl: CapCutAppController, engine: CapCutDraftEngine) -> None:
    def _safe(fn: Any) -> Any:
        try:
            return fn()
        except ToolError:
            raise
        except Exception as exc:
            raise ToolError(f"Error en CapCut MCP: {exc}") from exc

    @mcp.tool(description="Verifica CapCut Desktop, versiones instaladas, carpeta de proyectos, estado y FFmpeg.")
    def get_capcut_status() -> dict[str, Any]:
        return _safe(app_ctrl.get_status)

    @mcp.tool(description="Lista todos los proyectos locales de CapCut ordenados del mas reciente al mas antiguo.")
    def list_projects() -> list[dict[str, Any]]:
        return _safe(engine.list_projects)

    @mcp.tool(description="Crea un proyecto nuevo de CapCut registrado en root_meta_info.json (presets 16:9, 9:16, 1:1, 4:5, 4k).")
    def create_project(
        name: str,
        aspect_ratio: str = "16:9",
        fps: float = 30.0,
        width: int | None = None,
        height: int | None = None,
    ) -> dict[str, Any]:
        return _safe(lambda: engine.create_project(name, aspect_ratio, fps, width, height))

    @mcp.tool(description="Inspecciona un proyecto de CapCut: resolucion, FPS, duracion, pistas y cada segmento.")
    def inspect_project(project: str) -> dict[str, Any]:
        return _safe(lambda: engine.inspect_project(project))

    @mcp.tool(description="Crea respaldo ('backup'), lista respaldos ('list') o restaura un punto anterior ('restore').")
    def backup_or_restore_project(
        project: str,
        action: str = "backup",
        snapshot_name: str | None = None,
    ) -> dict[str, Any]:
        return _safe(lambda: engine.backup_or_restore(project, action, snapshot_name))

    @mcp.tool(description="Abre CapCut Desktop o lo reinicia si ya estaba abierto para recargar cambios en borradores.")
    def open_or_reload_capcut(restart_if_running: bool = True) -> dict[str, Any]:
        return _safe(lambda: app_ctrl.open_or_reload(restart_if_running))

    @mcp.tool(description="Analiza un archivo local de video, imagen o audio y devuelve resolucion, duracion, FPS y pistas.")
    def probe_media(file_path: str) -> dict[str, Any]:
        return _safe(lambda: probe_media_file(file_path))

    @mcp.tool(description="Agrega una pista nueva al proyecto ('video', 'audio', 'text', 'effect', 'filter' o 'sticker').")
    def add_track(project: str, track_type: str = "video", name: str = "") -> dict[str, Any]:
        return _safe(lambda: engine.add_track(project, track_type, name))

    @mcp.tool(description="Inserta un clip de video en la pista indicada (si start_sec es None, se anade al final).")
    def add_video_clip(
        project: str,
        file_path: str,
        start_sec: float | None = None,
        source_start_sec: float = 0.0,
        duration_sec: float | None = None,
        track_index: int = 0,
        volume: float = 1.0,
        speed: float = 1.0,
    ) -> dict[str, Any]:
        return _safe(
            lambda: engine.add_video_clip(project, file_path, start_sec, source_start_sec, duration_sec, track_index, volume, speed)
        )

    @mcp.tool(description="Inserta una imagen, overlay o logo en una pista de video con duracion, escala y posicion.")
    def add_image_clip(
        project: str,
        file_path: str,
        start_sec: float | None = None,
        duration_sec: float = 4.0,
        track_index: int = 0,
        scale: float = 1.0,
        pos_x: float = 0.0,
        pos_y: float = 0.0,
    ) -> dict[str, Any]:
        return _safe(
            lambda: engine.add_image_clip(project, file_path, start_sec, duration_sec, track_index, scale, pos_x, pos_y)
        )

    @mcp.tool(description="Divide un clip existente en dos segmentos en el segundo exacto del timeline.")
    def split_clip(project: str, segment_id: str, split_at_sec: float) -> dict[str, Any]:
        return _safe(lambda: engine.split_clip(project, segment_id, split_at_sec))

    @mcp.tool(description="Recorta ('trim'), mueve ('move') o elimina ('delete', con ripple opcional) un segmento.")
    def edit_or_delete_clip(
        project: str,
        segment_id: str,
        action: str = "trim",
        new_start_sec: float | None = None,
        new_duration_sec: float | None = None,
        new_source_start_sec: float | None = None,
        ripple: bool = False,
    ) -> dict[str, Any]:
        return _safe(
            lambda: engine.edit_or_delete_clip(project, segment_id, action, new_start_sec, new_duration_sec, new_source_start_sec, ripple)
        )

    @mcp.tool(description="Ajusta escala, posicion normalizada (-1 a 1), rotacion, opacidad y volteo de un clip.")
    def set_clip_transform(
        project: str,
        segment_id: str,
        scale_x: float | None = None,
        scale_y: float | None = None,
        pos_x: float | None = None,
        pos_y: float | None = None,
        rotation_deg: float | None = None,
        opacity: float | None = None,
        flip_horizontal: bool | None = None,
        flip_vertical: bool | None = None,
    ) -> dict[str, Any]:
        return _safe(
            lambda: engine.set_clip_transform(project, segment_id, scale_x, scale_y, pos_x, pos_y, rotation_deg, opacity, flip_horizontal, flip_vertical)
        )

    @mcp.tool(description="Cambia la velocidad del clip (0.1x a 10.0x) y recalcula su duracion en la linea de tiempo.")
    def set_clip_speed(project: str, segment_id: str, speed: float) -> dict[str, Any]:
        return _safe(lambda: engine.set_clip_speed(project, segment_id, speed))

    @mcp.tool(description="Agrega un keyframe animado ('scale_x', 'scale_y', 'position_x', 'position_y', 'rotation', 'opacity', 'volume').")
    def add_keyframe(
        project: str,
        segment_id: str,
        property_name: str,
        time_offset_sec: float,
        value: float,
    ) -> dict[str, Any]:
        return _safe(lambda: engine.add_keyframe(project, segment_id, property_name, time_offset_sec, value))

    @mcp.tool(description="Configura el fondo del lienzo de un clip: color solido ('color') o desenfoque ('blur').")
    def set_canvas_background(
        project: str,
        segment_id: str,
        mode: str = "color",
        color_hex: str = "#111827",
        blur_amount: float = 0.45,
    ) -> dict[str, Any]:
        return _safe(lambda: engine.set_canvas_background(project, segment_id, mode, color_hex, blur_amount))

    @mcp.tool(description="Agrega una transicion entre clips con nombre y duracion en segundos.")
    def add_transition(
        project: str,
        segment_id: str,
        transition_name: str = "Mix",
        duration_sec: float = 0.5,
    ) -> dict[str, Any]:
        return _safe(lambda: engine.add_transition(project, segment_id, transition_name, duration_sec))

    @mcp.tool(description="Inserta musica, voz en off o efectos de sonido con volumen y fundidos fade_in/fade_out.")
    def add_audio_clip(
        project: str,
        file_path: str,
        start_sec: float = 0.0,
        source_start_sec: float = 0.0,
        duration_sec: float | None = None,
        track_index: int = 0,
        volume: float = 1.0,
        fade_in_sec: float = 0.0,
        fade_out_sec: float = 0.0,
    ) -> dict[str, Any]:
        return _safe(
            lambda: engine.add_audio_clip(project, file_path, start_sec, source_start_sec, duration_sec, track_index, volume, fade_in_sec, fade_out_sec)
        )

    @mcp.tool(description="Modifica volumen, silencio y fundidos fade_in/fade_out de cualquier clip de audio o video.")
    def set_audio_properties(
        project: str,
        segment_id: str,
        volume: float | None = None,
        mute: bool | None = None,
        fade_in_sec: float | None = None,
        fade_out_sec: float | None = None,
    ) -> dict[str, Any]:
        return _safe(lambda: engine.set_audio_properties(project, segment_id, volume, mute, fade_in_sec, fade_out_sec))

    @mcp.tool(description="Extrae el audio de un clip de video a WAV 48kHz y lo inserta en una pista independiente.")
    def extract_audio_from_video(
        project: str,
        video_segment_id: str,
        mute_original: bool = True,
        audio_track_index: int = 0,
    ) -> dict[str, Any]:
        return _safe(lambda: engine.extract_audio_from_video(project, video_segment_id, mute_original, audio_track_index))

    @mcp.tool(description="Agrega un titulo o texto estilizado en la linea de tiempo con color, fondo, borde y posicion.")
    def add_text_overlay(
        project: str,
        text: str,
        start_sec: float = 0.0,
        duration_sec: float = 3.0,
        font_size: float = 9.0,
        color_hex: str = "#FFFFFF",
        bg_color_hex: str | None = None,
        bg_alpha: float = 0.75,
        stroke_color_hex: str | None = "#000000",
        pos_x: float = 0.0,
        pos_y: float = -0.65,
        bold: bool = True,
        italic: bool = False,
        track_index: int = 0,
    ) -> dict[str, Any]:
        return _safe(
            lambda: engine.add_text_overlay(project, text, start_sec, duration_sec, font_size, color_hex, bg_color_hex, bg_alpha, stroke_color_hex, pos_x, pos_y, bold, italic, track_index)
        )

    @mcp.tool(description="Importa subtitulos masivos desde un archivo .srt o desde una lista estructurada.")
    def import_srt_subtitles(
        project: str,
        srt_file_path: str | None = None,
        subtitles: list[dict[str, Any]] | None = None,
        font_size: float = 7.5,
        color_hex: str = "#FFFFFF",
        bg_color_hex: str | None = "#111827",
        stroke_color_hex: str | None = "#000000",
        pos_y: float = -0.75,
        track_index: int = 0,
    ) -> dict[str, Any]:
        return _safe(
            lambda: engine.import_srt_subtitles(project, srt_file_path, subtitles, font_size, color_hex, bg_color_hex, stroke_color_hex, pos_y, track_index)
        )

    @mcp.tool(description="Edita el contenido, tamano, color HEX o posicion de un titulo o subtitulo existente.")
    def update_text_clip(
        project: str,
        segment_id: str,
        text: str | None = None,
        font_size: float | None = None,
        color_hex: str | None = None,
        pos_x: float | None = None,
        pos_y: float | None = None,
    ) -> dict[str, Any]:
        return _safe(lambda: engine.update_text_clip(project, segment_id, text, font_size, color_hex, pos_x, pos_y))

    @mcp.tool(description="Aplica ajustes de color (-1.0 a 1.0): brillo, contraste, saturacion, temperatura y nitidez.")
    def set_color_adjustments(
        project: str,
        segment_id: str,
        brightness: float = 0.0,
        contrast: float = 0.0,
        saturation: float = 0.0,
        temperature: float = 0.0,
        sharpness: float = 0.0,
    ) -> dict[str, Any]:
        return _safe(lambda: engine.set_color_adjustments(project, segment_id, brightness, contrast, saturation, temperature, sharpness))

    @mcp.tool(description="Agrega un segmento en pista de efecto ('effect') o filtro ('filter') durante un rango de tiempo.")
    def add_visual_effect_or_filter(
        project: str,
        name: str,
        effect_type: str = "effect",
        start_sec: float = 0.0,
        duration_sec: float = 3.0,
        intensity: float = 0.8,
    ) -> dict[str, Any]:
        return _safe(lambda: engine.add_visual_effect_or_filter(project, name, effect_type, start_sec, duration_sec, intensity))

    @mcp.tool(description="Exporta una vista previa rapida en MP4 de la pista principal usando FFmpeg.")
    def render_preview_mp4(project: str, output_path: str | None = None) -> dict[str, Any]:
        return _safe(lambda: engine.render_preview_mp4(project, output_path))
