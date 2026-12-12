from __future__ import annotations

import copy
import json
import re
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any

from .capcut_app import CapCutAppController
from .config import BACKUPS_DIR, DRAFTS_DIR, PREVIEWS_DIR, ROOT_META_FILE
from .draft_schema import (
    ASPECT_PRESETS,
    KEYFRAME_PROPERTY_MAP,
    build_audio_material,
    build_canvas_material,
    build_draft_meta_info,
    build_empty_draft_content,
    build_segment,
    build_speed_material,
    build_text_material,
    build_track,
    build_video_material,
    hex_to_rgb_float,
    new_id,
)
from .media_probe import get_ffmpeg_exe, probe_media_file, sec_to_us, us_to_sec

CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)


class CapCutDraftEngine:
    def __init__(self, app_ctrl: CapCutAppController) -> None:
        self.app = app_ctrl

    def _resolve_project_dir(self, project: str) -> Path:
        p = Path(project)
        if p.is_absolute() and p.exists():
            return p
        direct = DRAFTS_DIR / project
        if direct.exists():
            return direct
        if DRAFTS_DIR.exists():
            for d in DRAFTS_DIR.iterdir():
                if not d.is_dir():
                    continue
                meta_file = d / "draft_meta_info.json"
                if meta_file.exists():
                    try:
                        meta = json.loads(meta_file.read_text(encoding="utf-8"))
                        if str(meta.get("draft_name", "")).lower() == project.lower():
                            return d
                    except Exception:
                        pass
        raise FileNotFoundError(f"No se encontro el proyecto '{project}' en {DRAFTS_DIR}")

    def _content_path(self, pdir: Path) -> Path:
        p = pdir / "draft_content.json"
        if p.exists():
            return p
        alt = pdir / "draft_info.json"
        if alt.exists():
            return alt
        return p

    def _snapshot(self, pdir: Path, tag: str = "auto") -> Path:
        bdir = BACKUPS_DIR / pdir.name
        bdir.mkdir(parents=True, exist_ok=True)
        ts = time.strftime("%Y%m%d_%H%M%S")
        snap = bdir / f"{ts}_{tag}_draft_content.json"
        src = self._content_path(pdir)
        if src.exists():
            shutil.copy2(src, snap)
        snaps = sorted(bdir.glob("*_draft_content.json"))
        for old in snaps[:-25]:
            old.unlink(missing_ok=True)
        return snap

    def _load(self, project: str) -> tuple[Path, dict[str, Any]]:
        pdir = self._resolve_project_dir(project)
        cpath = self._content_path(pdir)
        raw = cpath.read_text(encoding="utf-8")
        if not raw.lstrip().startswith("{"):
            raise RuntimeError(f"El archivo {cpath.name} no es JSON plano legible.")
        return pdir, json.loads(raw)

    def _recalc_duration(self, data: dict[str, Any]) -> int:
        max_end = 0
        for tr in data.get("tracks", []):
            for seg in tr.get("segments", []):
                t = seg.get("target_timerange") or {}
                end = int(t.get("start", 0)) + int(t.get("duration", 0))
                if end > max_end:
                    max_end = end
        data["duration"] = max_end
        data["update_time"] = int(time.time() * 1_000_000)
        return max_end

    def _sync_meta_and_root(self, pdir: Path, data: dict[str, Any]) -> None:
        now_us = int(time.time() * 1_000_000)
        dur = int(data.get("duration", 0))
        meta_file = pdir / "draft_meta_info.json"
        meta: dict[str, Any]
        if meta_file.exists():
            try:
                meta = json.loads(meta_file.read_text(encoding="utf-8"))
            except Exception:
                meta = build_draft_meta_info(pdir.name, pdir, data.get("id", new_id()))
        else:
            meta = build_draft_meta_info(pdir.name, pdir, data.get("id", new_id()))

        meta["tm_draft_modified"] = now_us
        meta["tm_duration"] = dur
        meta_file.write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")

        if ROOT_META_FILE.exists():
            try:
                root_meta = json.loads(ROOT_META_FILE.read_text(encoding="utf-8"))
                store = root_meta.setdefault("all_draft_store", [])
                fold_norm = str(pdir).replace("\\", "/")
                entry = next(
                    (e for e in store if str(e.get("draft_fold_path", "")).replace("\\", "/").lower() == fold_norm.lower()),
                    None,
                )
                if entry is None:
                    entry = {
                        "cloud_draft_cover": False,
                        "cloud_draft_sync": False,
                        "draft_cloud_last_action_download": False,
                        "draft_cloud_purchase_info": "",
                        "draft_cloud_template_id": "",
                        "draft_cloud_tutorial_info": "",
                        "draft_cloud_videocut_purchase_info": "",
                        "draft_cover": f"{fold_norm}/draft_cover.jpg",
                        "draft_fold_path": fold_norm,
                        "draft_id": meta.get("draft_id", data.get("id", new_id())),
                        "draft_is_ai_shorts": False,
                        "draft_is_cloud_temp_draft": False,
                        "draft_is_invisible": False,
                        "draft_is_web_article_video": False,
                        "draft_json_file": f"{fold_norm}/draft_content.json",
                        "draft_name": meta.get("draft_name", pdir.name),
                        "draft_new_version": "",
                        "draft_root_path": str(DRAFTS_DIR).replace("\\", "/"),
                        "draft_timeline_materials_size": 0,
                        "draft_type": "",
                        "draft_web_article_video_enter_from": "",
                        "streaming_edit_draft_ready": True,
                        "tm_draft_cloud_completed": "",
                        "tm_draft_cloud_entry_id": -1,
                        "tm_draft_cloud_modified": 0,
                        "tm_draft_cloud_parent_entry_id": -1,
                        "tm_draft_cloud_space_id": -1,
                        "tm_draft_create": meta.get("tm_draft_create", now_us),
                        "tm_draft_modified": now_us,
                        "tm_draft_removed": 0,
                        "tm_duration": dur,
                    }
                    store.insert(0, entry)
                else:
                    entry["tm_draft_modified"] = now_us
                    entry["tm_duration"] = dur
                    entry["draft_name"] = meta.get("draft_name", pdir.name)
                ROOT_META_FILE.write_text(json.dumps(root_meta, ensure_ascii=False), encoding="utf-8")
            except Exception:
                pass

    def _save(self, pdir: Path, data: dict[str, Any], tag: str = "edit") -> dict[str, Any]:
        self._snapshot(pdir, tag=tag)
        dur = self._recalc_duration(data)
        cpath = self._content_path(pdir)
        cpath.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        self._sync_meta_and_root(pdir, data)
        out: dict[str, Any] = {"project_duration_sec": us_to_sec(dur)}
        if self.app.is_running():
            out["capcut_running_note"] = (
                "CapCut Desktop esta abierto; llama a open_or_reload_capcut(restart_if_running=True) "
                "al terminar las ediciones para recargar la linea de tiempo."
            )
        return out

    def _get_or_create_track(self, data: dict[str, Any], track_type: str, track_index: int | None = None) -> tuple[int, dict[str, Any]]:
        tracks = data.setdefault("tracks", [])
        matching = [(i, t) for i, t in enumerate(tracks) if t.get("type") == track_type]
        if track_index is not None:
            if 0 <= track_index < len(matching):
                return matching[track_index]
            if 0 <= track_index < len(tracks) and tracks[track_index].get("type") == track_type:
                return track_index, tracks[track_index]
        if matching:
            return matching[0]
        tr = build_track(track_type)
        tracks.append(tr)
        return len(tracks) - 1, tr

    def _track_end_us(self, track: dict[str, Any]) -> int:
        end = 0
        for s in track.get("segments", []):
            tr = s.get("target_timerange") or {}
            end = max(end, int(tr.get("start", 0)) + int(tr.get("duration", 0)))
        return end

    def _find_segment(self, data: dict[str, Any], segment_id: str) -> tuple[dict[str, Any], int, dict[str, Any]]:
        for tr in data.get("tracks", []):
            for idx, seg in enumerate(tr.get("segments", [])):
                if seg.get("id") == segment_id:
                    return tr, idx, seg
        raise ValueError(f"No se encontro el segmento '{segment_id}' en el proyecto.")

    def list_projects(self) -> list[dict[str, Any]]:
        if not DRAFTS_DIR.exists():
            return []
        items = []
        for d in sorted(DRAFTS_DIR.iterdir(), key=lambda x: x.stat().st_mtime, reverse=True):
            if not d.is_dir() or d.name.startswith("."):
                continue
            cpath = self._content_path(d)
            if not cpath.exists():
                continue
            name = d.name
            dur_us = 0
            meta_file = d / "draft_meta_info.json"
            if meta_file.exists():
                try:
                    meta = json.loads(meta_file.read_text(encoding="utf-8"))
                    name = meta.get("draft_name") or d.name
                    dur_us = int(meta.get("tm_duration", 0))
                except Exception:
                    pass
            items.append(
                {
                    "folder": d.name,
                    "name": name,
                    "path": str(d),
                    "duration_sec": us_to_sec(dur_us),
                }
            )
        return items

    def create_project(
        self,
        name: str,
        aspect_ratio: str = "16:9",
        fps: float = 30.0,
        width: int | None = None,
        height: int | None = None,
    ) -> dict[str, Any]:
        safe_folder = re.sub(r'[<>:"/\\|?*]+', "_", name).strip() or f"Proyecto_{int(time.time())}"
        pdir = DRAFTS_DIR / safe_folder
        if pdir.exists():
            raise FileExistsError(f"Ya existe un proyecto llamado '{safe_folder}' en {DRAFTS_DIR}")
        pdir.mkdir(parents=True, exist_ok=True)
        for sub in ("Resources", "common_attachment", "matting", "qr_upload", "subdraft"):
            (pdir / sub).mkdir(exist_ok=True)

        pw, ph, ratio = ASPECT_PRESETS.get(aspect_ratio.lower(), (1920, 1080, aspect_ratio))
        w = int(width or pw)
        h = int(height or ph)
        versions = self.app.list_installed_versions()
        ver = ".".join(versions[-1].split(".")[:3]) if versions else "9.9.0"

        content = build_empty_draft_content(name=name, width=w, height=h, ratio=ratio, fps=fps, app_version=ver)
        meta = build_draft_meta_info(name=name, draft_dir=pdir, draft_id=content["id"])

        (pdir / "draft_content.json").write_text(json.dumps(content, ensure_ascii=False), encoding="utf-8")
        (pdir / "draft_meta_info.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
        (pdir / "draft_agency_config.json").write_text(
            json.dumps({"is_auto_agency_enabled": False, "is_auto_agency_popup": False, "is_single_agency_mode": False, "marterials": None, "use_converter": False, "video_resolution": h}),
            encoding="utf-8",
        )
        (pdir / "draft_virtual_store.json").write_text(
            json.dumps({"draft_materials": [], "draft_virtual_store": [{"type": 0, "value": [{"creation_time": int(time.time()), "display_name": "", "filter_type": 0, "id": "", "import_time": int(time.time()), "import_time_us": int(time.time() * 1_000_000), "sort_sub_type": 0, "sort_type": 0}]}]}),
            encoding="utf-8",
        )
        self._sync_meta_and_root(pdir, content)
        return {
            "created": True,
            "folder": safe_folder,
            "name": name,
            "path": str(pdir),
            "resolution": f"{w}x{h}",
            "aspect_ratio": ratio,
            "fps": fps,
        }

    def inspect_project(self, project: str) -> dict[str, Any]:
        pdir, data = self._load(project)
        mats = data.get("materials", {})
        mat_lookup: dict[str, dict[str, Any]] = {}
        for cat in ("videos", "audios", "texts", "video_effects", "effects", "transitions"):
            for m in mats.get(cat, []):
                mat_lookup[m.get("id", "")] = {"category": cat, **m}

        tracks_summary = []
        for idx, tr in enumerate(data.get("tracks", [])):
            segs = []
            for s in tr.get("segments", []):
                t_tr = s.get("target_timerange") or {}
                s_tr = s.get("source_timerange")
                m = mat_lookup.get(s.get("material_id", ""), {})
                label = m.get("material_name") or m.get("name") or ""
                if m.get("category") == "texts":
                    try:
                        label = json.loads(m.get("content", "{}")).get("text", "")[:60]
                    except Exception:
                        label = "texto"
                segs.append(
                    {
                        "segment_id": s.get("id"),
                        "material_id": s.get("material_id"),
                        "label": label,
                        "start_sec": us_to_sec(t_tr.get("start", 0)),
                        "duration_sec": us_to_sec(t_tr.get("duration", 0)),
                        "source_start_sec": us_to_sec(s_tr.get("start", 0)) if s_tr else None,
                        "speed": s.get("speed", 1.0),
                        "volume": s.get("volume", 1.0),
                        "keyframes": len(s.get("common_keyframes", [])),
                    }
                )
            tracks_summary.append(
                {
                    "index": idx,
                    "id": tr.get("id"),
                    "type": tr.get("type"),
                    "name": tr.get("name", ""),
                    "segment_count": len(segs),
                    "segments": segs,
                }
            )

        canvas = data.get("canvas_config", {})
        return {
            "folder": pdir.name,
            "name": data.get("name") or pdir.name,
            "path": str(pdir),
            "resolution": f"{canvas.get('width', 1920)}x{canvas.get('height', 1080)}",
            "ratio": canvas.get("ratio", "original"),
            "fps": data.get("fps", 30.0),
            "duration_sec": us_to_sec(data.get("duration", 0)),
            "tracks": tracks_summary,
        }

    def backup_or_restore(self, project: str, action: str = "backup", snapshot_name: str | None = None) -> dict[str, Any]:
        pdir = self._resolve_project_dir(project)
        bdir = BACKUPS_DIR / pdir.name
        bdir.mkdir(parents=True, exist_ok=True)
        act = action.strip().lower()
        if act == "list":
            snaps = [s.name for s in sorted(bdir.glob("*_draft_content.json"), reverse=True)]
            return {"project": pdir.name, "backups": snaps}
        if act == "backup":
            snap = self._snapshot(pdir, tag="manual")
            return {"backed_up": True, "snapshot": snap.name, "path": str(snap)}
        if act == "restore":
            snaps = sorted(bdir.glob("*_draft_content.json"), reverse=True)
            if not snaps:
                raise FileNotFoundError(f"No existen respaldos guardados para '{pdir.name}'.")
            target = (bdir / snapshot_name) if snapshot_name else snaps[0]
            if not target.exists():
                raise FileNotFoundError(f"No existe el respaldo '{target.name}'.")
            shutil.copy2(target, self._content_path(pdir))
            _, data = self._load(project)
            self._sync_meta_and_root(pdir, data)
            return {"restored": True, "snapshot": target.name}
        raise ValueError("action debe ser 'backup', 'list' o 'restore'.")

    def add_track(self, project: str, track_type: str = "video", name: str = "") -> dict[str, Any]:
        valid = {"video", "audio", "text", "effect", "filter", "sticker"}
        if track_type not in valid:
            raise ValueError(f"track_type invalido. Usa uno de: {sorted(valid)}")
        pdir, data = self._load(project)
        tr = build_track(track_type, name=name)
        data.setdefault("tracks", []).append(tr)
        meta = self._save(pdir, data, tag="add_track")
        return {"added": True, "track_id": tr["id"], "track_type": track_type, "index": len(data["tracks"]) - 1, **meta}

    def add_video_clip(
        self,
        project: str,
        file_path: str,
        start_sec: float | None = None,
        source_start_sec: float = 0.0,
        duration_sec: float | None = None,
        track_index: int = 0,
        volume: float = 1.0,
        speed: float = 1.0,
    ) -> dict[str, Any]:
        info = probe_media_file(file_path)
        pdir, data = self._load(project)
        _, tr = self._get_or_create_track(data, "video", track_index)

        total_src_us = info["duration_us"]
        src_start_us = sec_to_us(source_start_sec)
        src_dur_us = sec_to_us(duration_sec) if duration_sec is not None else max(100_000, total_src_us - src_start_us)
        spd = max(0.1, min(10.0, float(speed)))
        target_dur_us = max(100_000, int(round(src_dur_us / spd)))
        target_start_us = sec_to_us(start_sec) if start_sec is not None else self._track_end_us(tr)

        vmat = build_video_material(
            path=info["path"],
            name=info["name"],
            width=info["width"] or 1920,
            height=info["height"] or 1080,
            duration_us=total_src_us,
            media_type="video",
        )
        spd_mat = build_speed_material(spd)
        cnv_mat = build_canvas_material()
        mats = data["materials"]
        mats.setdefault("videos", []).append(vmat)
        mats.setdefault("speeds", []).append(spd_mat)
        mats.setdefault("canvases", []).append(cnv_mat)

        seg = build_segment(
            material_id=vmat["id"],
            target_start_us=target_start_us,
            target_duration_us=target_dur_us,
            source_start_us=src_start_us,
            source_duration_us=src_dur_us,
            extra_material_refs=[spd_mat["id"], cnv_mat["id"]],
            render_index=track_index,
            volume=volume,
            speed=spd,
        )
        tr["segments"].append(seg)
        tr["segments"].sort(key=lambda s: s["target_timerange"]["start"])
        meta = self._save(pdir, data, tag="add_video")
        return {
            "added": True,
            "segment_id": seg["id"],
            "material_id": vmat["id"],
            "start_sec": us_to_sec(target_start_us),
            "duration_sec": us_to_sec(target_dur_us),
            "source_info": info,
            **meta,
        }

    def add_image_clip(
        self,
        project: str,
        file_path: str,
        start_sec: float | None = None,
        duration_sec: float = 4.0,
        track_index: int = 0,
        scale: float = 1.0,
        pos_x: float = 0.0,
        pos_y: float = 0.0,
    ) -> dict[str, Any]:
        info = probe_media_file(file_path)
        pdir, data = self._load(project)
        _, tr = self._get_or_create_track(data, "video", track_index)

        dur_us = sec_to_us(duration_sec)
        target_start_us = sec_to_us(start_sec) if start_sec is not None else self._track_end_us(tr)

        vmat = build_video_material(
            path=info["path"],
            name=info["name"],
            width=info["width"] or 1920,
            height=info["height"] or 1080,
            duration_us=10_800_000_000,
            media_type="photo",
        )
        spd_mat = build_speed_material(1.0)
        cnv_mat = build_canvas_material()
        mats = data["materials"]
        mats.setdefault("videos", []).append(vmat)
        mats.setdefault("speeds", []).append(spd_mat)
        mats.setdefault("canvases", []).append(cnv_mat)

        seg = build_segment(
            material_id=vmat["id"],
            target_start_us=target_start_us,
            target_duration_us=dur_us,
            source_start_us=0,
            source_duration_us=dur_us,
            extra_material_refs=[spd_mat["id"], cnv_mat["id"]],
            render_index=track_index,
            volume=0.0,
            scale_x=scale,
            scale_y=scale,
            pos_x=pos_x,
            pos_y=pos_y,
        )
        tr["segments"].append(seg)
        tr["segments"].sort(key=lambda s: s["target_timerange"]["start"])
        meta = self._save(pdir, data, tag="add_image")
        return {
            "added": True,
            "segment_id": seg["id"],
            "material_id": vmat["id"],
            "start_sec": us_to_sec(target_start_us),
            "duration_sec": us_to_sec(dur_us),
            **meta,
        }

    def split_clip(self, project: str, segment_id: str, split_at_sec: float) -> dict[str, Any]:
        pdir, data = self._load(project)
        tr, idx, seg = self._find_segment(data, segment_id)
        t_start = int(seg["target_timerange"]["start"])
        t_dur = int(seg["target_timerange"]["duration"])
        split_us = sec_to_us(split_at_sec)
        if not (t_start < split_us < t_start + t_dur):
            raise ValueError(
                f"split_at_sec={split_at_sec} debe estar dentro del rango del clip "
                f"({us_to_sec(t_start)}s a {us_to_sec(t_start + t_dur)}s)."
            )

        left_dur = split_us - t_start
        right_dur = t_dur - left_dur
        right_seg = copy.deepcopy(seg)
        right_seg["id"] = new_id()

        seg["target_timerange"]["duration"] = left_dur
        right_seg["target_timerange"]["start"] = split_us
        right_seg["target_timerange"]["duration"] = right_dur

        if seg.get("source_timerange"):
            spd = float(seg.get("speed", 1.0))
            s_start = int(seg["source_timerange"]["start"])
            s_left = int(round(left_dur * spd))
            s_right = max(1, int(seg["source_timerange"]["duration"]) - s_left)
            seg["source_timerange"]["duration"] = s_left
            right_seg["source_timerange"]["start"] = s_start + s_left
            right_seg["source_timerange"]["duration"] = s_right

        tr["segments"].insert(idx + 1, right_seg)
        meta = self._save(pdir, data, tag="split")
        return {
            "split": True,
            "left_segment_id": seg["id"],
            "right_segment_id": right_seg["id"],
            "split_at_sec": us_to_sec(split_us),
            **meta,
        }

    def edit_or_delete_clip(
        self,
        project: str,
        segment_id: str,
        action: str = "trim",
        new_start_sec: float | None = None,
        new_duration_sec: float | None = None,
        new_source_start_sec: float | None = None,
        ripple: bool = False,
    ) -> dict[str, Any]:
        pdir, data = self._load(project)
        tr, idx, seg = self._find_segment(data, segment_id)
        act = action.strip().lower()

        if act == "delete":
            removed = tr["segments"].pop(idx)
            removed_dur = int(removed["target_timerange"]["duration"])
            removed_start = int(removed["target_timerange"]["start"])
            if ripple:
                for other in tr["segments"]:
                    if int(other["target_timerange"]["start"]) > removed_start:
                        other["target_timerange"]["start"] = max(0, int(other["target_timerange"]["start"]) - removed_dur)
            meta = self._save(pdir, data, tag="delete_clip")
            return {"deleted": True, "segment_id": segment_id, "ripple": ripple, **meta}

        if act in ("move", "trim"):
            if new_start_sec is not None:
                seg["target_timerange"]["start"] = sec_to_us(new_start_sec)
            if new_duration_sec is not None:
                nd_us = max(100_000, sec_to_us(new_duration_sec))
                seg["target_timerange"]["duration"] = nd_us
                if seg.get("source_timerange") is not None:
                    seg["source_timerange"]["duration"] = int(round(nd_us * float(seg.get("speed", 1.0))))
            if new_source_start_sec is not None and seg.get("source_timerange") is not None:
                seg["source_timerange"]["start"] = sec_to_us(new_source_start_sec)
            tr["segments"].sort(key=lambda s: s["target_timerange"]["start"])
            meta = self._save(pdir, data, tag=act)
            return {
                "updated": True,
                "segment_id": segment_id,
                "start_sec": us_to_sec(seg["target_timerange"]["start"]),
                "duration_sec": us_to_sec(seg["target_timerange"]["duration"]),
                **meta,
            }

        raise ValueError("action debe ser 'trim', 'move' o 'delete'.")

    def set_clip_transform(
        self,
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
        pdir, data = self._load(project)
        _, _, seg = self._find_segment(data, segment_id)
        clip = seg.setdefault(
            "clip",
            {"alpha": 1.0, "flip": {"horizontal": False, "vertical": False}, "rotation": 0.0, "scale": {"x": 1.0, "y": 1.0}, "transform": {"x": 0.0, "y": 0.0}},
        )
        if scale_x is not None:
            clip["scale"]["x"] = float(scale_x)
            if scale_y is None:
                clip["scale"]["y"] = float(scale_x)
        if scale_y is not None:
            clip["scale"]["y"] = float(scale_y)
        if pos_x is not None:
            clip["transform"]["x"] = float(pos_x)
        if pos_y is not None:
            clip["transform"]["y"] = float(pos_y)
        if rotation_deg is not None:
            clip["rotation"] = float(rotation_deg)
        if opacity is not None:
            clip["alpha"] = max(0.0, min(1.0, float(opacity)))
        if flip_horizontal is not None:
            clip["flip"]["horizontal"] = bool(flip_horizontal)
        if flip_vertical is not None:
            clip["flip"]["vertical"] = bool(flip_vertical)

        meta = self._save(pdir, data, tag="transform")
        return {"updated": True, "segment_id": segment_id, "clip": clip, **meta}

    def set_clip_speed(self, project: str, segment_id: str, speed: float) -> dict[str, Any]:
        spd = max(0.1, min(10.0, float(speed)))
        pdir, data = self._load(project)
        _, _, seg = self._find_segment(data, segment_id)
        seg["speed"] = spd

        speeds = data["materials"].setdefault("speeds", [])
        spd_obj = next((s for s in speeds if s["id"] in seg.get("extra_material_refs", [])), None)
        if spd_obj is None:
            spd_obj = build_speed_material(spd)
            speeds.append(spd_obj)
            seg.setdefault("extra_material_refs", []).append(spd_obj["id"])
        else:
            spd_obj["speed"] = spd

        if seg.get("source_timerange"):
            src_dur = int(seg["source_timerange"]["duration"])
            seg["target_timerange"]["duration"] = max(100_000, int(round(src_dur / spd)))

        meta = self._save(pdir, data, tag="speed")
        return {
            "updated": True,
            "segment_id": segment_id,
            "speed": spd,
            "new_duration_sec": us_to_sec(seg["target_timerange"]["duration"]),
            **meta,
        }

    def add_keyframe(
        self,
        project: str,
        segment_id: str,
        property_name: str,
        time_offset_sec: float,
        value: float,
    ) -> dict[str, Any]:
        prop_key = KEYFRAME_PROPERTY_MAP.get(property_name.strip().lower())
        if not prop_key:
            raise ValueError(f"property_name invalido. Usa uno de: {sorted(KEYFRAME_PROPERTY_MAP.keys())}")
        pdir, data = self._load(project)
        _, _, seg = self._find_segment(data, segment_id)
        kfs = seg.setdefault("common_keyframes", [])
        kf_group = next((k for k in kfs if k.get("property_type") == prop_key), None)
        if kf_group is None:
            kf_group = {"id": new_id(), "keyframe_list": [], "material_id": "", "property_type": prop_key}
            kfs.append(kf_group)

        offset_us = sec_to_us(time_offset_sec)
        kf_item = {
            "curveType": "Line",
            "graphID": "",
            "id": new_id(),
            "left_control": {"x": 0.0, "y": 0.0},
            "right_control": {"x": 0.0, "y": 0.0},
            "time_offset": offset_us,
            "values": [float(value)],
        }
        kf_group["keyframe_list"] = [k for k in kf_group["keyframe_list"] if k.get("time_offset") != offset_us]
        kf_group["keyframe_list"].append(kf_item)
        kf_group["keyframe_list"].sort(key=lambda k: k["time_offset"])
        meta = self._save(pdir, data, tag="keyframe")
        return {
            "added": True,
            "segment_id": segment_id,
            "property": prop_key,
            "time_offset_sec": us_to_sec(offset_us),
            "value": float(value),
            **meta,
        }

    def set_canvas_background(
        self,
        project: str,
        segment_id: str,
        mode: str = "color",
        color_hex: str = "#111827",
        blur_amount: float = 0.45,
    ) -> dict[str, Any]:
        pdir, data = self._load(project)
        _, _, seg = self._find_segment(data, segment_id)
        canvases = data["materials"].setdefault("canvases", [])
        cnv = next((c for c in canvases if c["id"] in seg.get("extra_material_refs", [])), None)
        ctype = "canvas_blur" if mode.strip().lower() == "blur" else "canvas_color"
        if cnv is None:
            cnv = build_canvas_material(canvas_type=ctype, color=color_hex, blur=blur_amount if ctype == "canvas_blur" else 0.0)
            canvases.append(cnv)
            seg.setdefault("extra_material_refs", []).append(cnv["id"])
        else:
            cnv["type"] = ctype
            cnv["color"] = color_hex
            cnv["blur"] = float(blur_amount) if ctype == "canvas_blur" else 0.0
        meta = self._save(pdir, data, tag="canvas")
        return {"updated": True, "segment_id": segment_id, "canvas": cnv, **meta}

    def add_transition(
        self,
        project: str,
        segment_id: str,
        transition_name: str = "Mix",
        duration_sec: float = 0.5,
    ) -> dict[str, Any]:
        pdir, data = self._load(project)
        _, _, seg = self._find_segment(data, segment_id)
        t_mat = {
            "category_id": "",
            "category_name": "Overlay",
            "duration": sec_to_us(duration_sec),
            "effect_id": "",
            "id": new_id(),
            "is_overlap": True,
            "name": transition_name,
            "path": "",
            "platform": "all",
            "request_id": "",
            "resource_id": "",
            "source_platform": 0,
            "type": "transition",
        }
        data["materials"].setdefault("transitions", []).append(t_mat)
        seg.setdefault("extra_material_refs", []).append(t_mat["id"])
        meta = self._save(pdir, data, tag="transition")
        return {"added": True, "segment_id": segment_id, "transition_id": t_mat["id"], "name": transition_name, "duration_sec": duration_sec, **meta}

    def add_audio_clip(
        self,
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
        info = probe_media_file(file_path)
        pdir, data = self._load(project)
        _, tr = self._get_or_create_track(data, "audio", track_index)

        total_us = info["duration_us"]
        src_start_us = sec_to_us(source_start_sec)
        dur_us = sec_to_us(duration_sec) if duration_sec is not None else max(100_000, total_us - src_start_us)
        target_start_us = sec_to_us(start_sec)

        amat = build_audio_material(path=info["path"], name=info["name"], duration_us=total_us)
        spd_mat = build_speed_material(1.0)
        mats = data["materials"]
        mats.setdefault("audios", []).append(amat)
        mats.setdefault("speeds", []).append(spd_mat)
        extra = [spd_mat["id"]]

        if fade_in_sec > 0 or fade_out_sec > 0:
            fade = {
                "fade_in_duration": sec_to_us(fade_in_sec),
                "fade_out_duration": sec_to_us(fade_out_sec),
                "fade_type": 0,
                "id": new_id(),
                "type": "audio_fade",
            }
            mats.setdefault("audio_fades", []).append(fade)
            extra.append(fade["id"])

        seg = build_segment(
            material_id=amat["id"],
            target_start_us=target_start_us,
            target_duration_us=dur_us,
            source_start_us=src_start_us,
            source_duration_us=dur_us,
            extra_material_refs=extra,
            volume=volume,
        )
        tr["segments"].append(seg)
        tr["segments"].sort(key=lambda s: s["target_timerange"]["start"])
        meta = self._save(pdir, data, tag="add_audio")
        return {
            "added": True,
            "segment_id": seg["id"],
            "material_id": amat["id"],
            "start_sec": us_to_sec(target_start_us),
            "duration_sec": us_to_sec(dur_us),
            **meta,
        }

    def set_audio_properties(
        self,
        project: str,
        segment_id: str,
        volume: float | None = None,
        mute: bool | None = None,
        fade_in_sec: float | None = None,
        fade_out_sec: float | None = None,
    ) -> dict[str, Any]:
        pdir, data = self._load(project)
        _, _, seg = self._find_segment(data, segment_id)
        if mute is True:
            seg["volume"] = 0.0
        elif volume is not None:
            seg["volume"] = max(0.0, min(5.0, float(volume)))
            if seg["volume"] > 0:
                seg["last_nonzero_volume"] = seg["volume"]
        elif mute is False and seg.get("volume", 0.0) == 0.0:
            seg["volume"] = float(seg.get("last_nonzero_volume", 1.0))

        if fade_in_sec is not None or fade_out_sec is not None:
            fades = data["materials"].setdefault("audio_fades", [])
            fade = next((f for f in fades if f["id"] in seg.get("extra_material_refs", [])), None)
            if fade is None:
                fade = {
                    "fade_in_duration": sec_to_us(fade_in_sec or 0.0),
                    "fade_out_duration": sec_to_us(fade_out_sec or 0.0),
                    "fade_type": 0,
                    "id": new_id(),
                    "type": "audio_fade",
                }
                fades.append(fade)
                seg.setdefault("extra_material_refs", []).append(fade["id"])
            else:
                if fade_in_sec is not None:
                    fade["fade_in_duration"] = sec_to_us(fade_in_sec)
                if fade_out_sec is not None:
                    fade["fade_out_duration"] = sec_to_us(fade_out_sec)

        meta = self._save(pdir, data, tag="audio_props")
        return {"updated": True, "segment_id": segment_id, "volume": seg["volume"], **meta}

    def extract_audio_from_video(
        self,
        project: str,
        video_segment_id: str,
        mute_original: bool = True,
        audio_track_index: int = 0,
    ) -> dict[str, Any]:
        ffmpeg = get_ffmpeg_exe()
        if not ffmpeg:
            raise RuntimeError("No se encontro ffmpeg para extraer el audio.")
        pdir, data = self._load(project)
        _, _, vseg = self._find_segment(data, video_segment_id)
        vmat = next((v for v in data["materials"].get("videos", []) if v["id"] == vseg["material_id"]), None)
        if not vmat:
            raise ValueError("El segmento indicado no corresponde a un material de video.")

        out_dir = pdir / "Resources" / "extracted_audio"
        out_dir.mkdir(parents=True, exist_ok=True)
        out_wav = out_dir / f"{Path(vmat['path']).stem}_{vseg['id'][:8]}.wav"

        res = subprocess.run(
            [ffmpeg, "-y", "-i", vmat["path"], "-vn", "-acodec", "pcm_s16le", "-ar", "48000", "-ac", "2", str(out_wav)],
            capture_output=True,
            text=True,
            timeout=120,
            creationflags=CREATE_NO_WINDOW,
        )
        if res.returncode != 0 or not out_wav.exists():
            raise RuntimeError(f"Error extrayendo audio con ffmpeg: {res.stderr[-400:]}")

        if mute_original:
            vseg["volume"] = 0.0
            self._save(pdir, data, tag="mute_orig")

        src_tr = vseg.get("source_timerange") or {"start": 0, "duration": vseg["target_timerange"]["duration"]}
        return self.add_audio_clip(
            project=project,
            file_path=str(out_wav),
            start_sec=us_to_sec(vseg["target_timerange"]["start"]),
            source_start_sec=us_to_sec(src_tr["start"]),
            duration_sec=us_to_sec(vseg["target_timerange"]["duration"]),
            track_index=audio_track_index,
        )

    def add_text_overlay(
        self,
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
        pdir, data = self._load(project)
        _, tr = self._get_or_create_track(data, "text", track_index)
        tmat = build_text_material(
            text=text,
            font_size=font_size,
            color_hex=color_hex,
            bg_color_hex=bg_color_hex,
            bg_alpha=bg_alpha,
            stroke_color_hex=stroke_color_hex,
            bold=bold,
            italic=italic,
        )
        data["materials"].setdefault("texts", []).append(tmat)
        seg = build_segment(
            material_id=tmat["id"],
            target_start_us=sec_to_us(start_sec),
            target_duration_us=max(100_000, sec_to_us(duration_sec)),
            render_index=14000 + track_index,
            pos_x=pos_x,
            pos_y=pos_y,
        )
        tr["segments"].append(seg)
        tr["segments"].sort(key=lambda s: s["target_timerange"]["start"])
        meta = self._save(pdir, data, tag="add_text")
        return {
            "added": True,
            "segment_id": seg["id"],
            "material_id": tmat["id"],
            "text": text,
            "start_sec": start_sec,
            "duration_sec": duration_sec,
            **meta,
        }

    def _parse_srt(self, srt_text: str) -> list[dict[str, Any]]:
        entries: list[dict[str, Any]] = []
        blocks = re.split(r"\r?\n\r?\n+", srt_text.strip())
        pat = re.compile(r"(\d+):(\d+):(\d+)[,.](\d+)\s*-->\s*(\d+):(\d+):(\d+)[,.](\d+)")
        for b in blocks:
            lines = [ln.strip() for ln in b.splitlines() if ln.strip()]
            if len(lines) < 2:
                continue
            time_idx = 1 if pat.search(lines[1]) else 0
            m = pat.search(lines[time_idx])
            if not m:
                continue
            h1, m1, s1, ms1, h2, m2, s2, ms2 = [int(x) for x in m.groups()]
            t1 = h1 * 3600 + m1 * 60 + s1 + ms1 / 1000.0
            t2 = h2 * 3600 + m2 * 60 + s2 + ms2 / 1000.0
            body = "\n".join(lines[time_idx + 1 :])
            if body and t2 > t1:
                entries.append({"start_sec": t1, "end_sec": t2, "text": body})
        return entries

    def import_srt_subtitles(
        self,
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
        items: list[dict[str, Any]] = []
        if srt_file_path:
            raw = Path(srt_file_path).read_text(encoding="utf-8-sig", errors="ignore")
            items = self._parse_srt(raw)
        elif subtitles:
            items = subtitles
        else:
            raise ValueError("Debes proporcionar 'srt_file_path' o una lista en 'subtitles'.")

        pdir, data = self._load(project)
        _, tr = self._get_or_create_track(data, "text", track_index)
        created_ids = []
        for it in items:
            s_sec = float(it["start_sec"])
            e_sec = float(it["end_sec"])
            dur = max(0.1, e_sec - s_sec)
            tmat = build_text_material(
                text=str(it["text"]),
                font_size=font_size,
                color_hex=color_hex,
                bg_color_hex=bg_color_hex,
                bg_alpha=0.72 if bg_color_hex else 0.0,
                stroke_color_hex=stroke_color_hex,
                bold=True,
            )
            data["materials"].setdefault("texts", []).append(tmat)
            seg = build_segment(
                material_id=tmat["id"],
                target_start_us=sec_to_us(s_sec),
                target_duration_us=sec_to_us(dur),
                render_index=14000 + track_index,
                pos_x=0.0,
                pos_y=pos_y,
            )
            tr["segments"].append(seg)
            created_ids.append(seg["id"])

        tr["segments"].sort(key=lambda s: s["target_timerange"]["start"])
        meta = self._save(pdir, data, tag="import_srt")
        return {"imported_count": len(created_ids), "segment_ids": created_ids, **meta}

    def update_text_clip(
        self,
        project: str,
        segment_id: str,
        text: str | None = None,
        font_size: float | None = None,
        color_hex: str | None = None,
        pos_x: float | None = None,
        pos_y: float | None = None,
    ) -> dict[str, Any]:
        pdir, data = self._load(project)
        _, _, seg = self._find_segment(data, segment_id)
        tmat = next((t for t in data["materials"].get("texts", []) if t["id"] == seg["material_id"]), None)
        if not tmat:
            raise ValueError("El segmento indicado no es un clip de texto.")

        c_obj = json.loads(tmat.get("content", '{"styles":[{}],"text":""}'))
        if text is not None:
            c_obj["text"] = text
            if c_obj.get("styles"):
                c_obj["styles"][0]["range"] = [0, len(text)]
        if font_size is not None:
            tmat["font_size"] = float(font_size)
            if c_obj.get("styles"):
                c_obj["styles"][0]["size"] = float(font_size)
        if color_hex is not None:
            tmat["text_color"] = color_hex
            if c_obj.get("styles"):
                c_obj["styles"][0].setdefault("fill", {}).setdefault("content", {}).setdefault("solid", {})["color"] = hex_to_rgb_float(color_hex)
        tmat["content"] = json.dumps(c_obj, ensure_ascii=False)

        if pos_x is not None:
            seg["clip"]["transform"]["x"] = float(pos_x)
        if pos_y is not None:
            seg["clip"]["transform"]["y"] = float(pos_y)

        meta = self._save(pdir, data, tag="update_text")
        return {"updated": True, "segment_id": segment_id, "text": c_obj.get("text"), **meta}

    def set_color_adjustments(
        self,
        project: str,
        segment_id: str,
        brightness: float = 0.0,
        contrast: float = 0.0,
        saturation: float = 0.0,
        temperature: float = 0.0,
        sharpness: float = 0.0,
    ) -> dict[str, Any]:
        pdir, data = self._load(project)
        _, _, seg = self._find_segment(data, segment_id)
        effects = data["materials"].setdefault("effects", [])
        params = {
            "brightness": brightness,
            "contrast": contrast,
            "saturation": saturation,
            "temperature": temperature,
            "sharpen": sharpness,
        }
        added_ids = []
        for pname, val in params.items():
            if float(val) == 0.0:
                continue
            eff = {
                "category_id": "",
                "category_name": "adjust",
                "effect_id": "",
                "id": new_id(),
                "name": pname,
                "path": "",
                "platform": "all",
                "resource_id": "",
                "source_platform": 0,
                "type": pname,
                "value": max(-1.0, min(1.0, float(val))),
            }
            effects.append(eff)
            seg.setdefault("extra_material_refs", []).append(eff["id"])
            added_ids.append(eff["id"])

        meta = self._save(pdir, data, tag="color")
        return {"applied": True, "segment_id": segment_id, "adjust_ids": added_ids, "values": params, **meta}

    def add_visual_effect_or_filter(
        self,
        project: str,
        name: str,
        effect_type: str = "effect",
        start_sec: float = 0.0,
        duration_sec: float = 3.0,
        intensity: float = 0.8,
    ) -> dict[str, Any]:
        etype = "filter" if effect_type.strip().lower() == "filter" else "effect"
        pdir, data = self._load(project)
        _, tr = self._get_or_create_track(data, etype, 0)
        mat = {
            "adjust_params": [{"default_value": float(intensity), "name": "intensity", "value": float(intensity)}],
            "category_id": "",
            "category_name": etype,
            "effect_id": "",
            "id": new_id(),
            "name": name,
            "path": "",
            "platform": "all",
            "resource_id": "",
            "source_platform": 0,
            "type": "video_effect" if etype == "effect" else "filter",
            "value": float(intensity),
        }
        bucket = "video_effects" if etype == "effect" else "effects"
        data["materials"].setdefault(bucket, []).append(mat)
        seg = build_segment(
            material_id=mat["id"],
            target_start_us=sec_to_us(start_sec),
            target_duration_us=max(100_000, sec_to_us(duration_sec)),
            render_index=10000,
        )
        tr["segments"].append(seg)
        tr["segments"].sort(key=lambda s: s["target_timerange"]["start"])
        meta = self._save(pdir, data, tag=f"add_{etype}")
        return {"added": True, "segment_id": seg["id"], "type": etype, "name": name, **meta}

    def render_preview_mp4(self, project: str, output_path: str | None = None) -> dict[str, Any]:
        ffmpeg = get_ffmpeg_exe()
        if not ffmpeg:
            raise RuntimeError("No se encontro ffmpeg para renderizar vista previa.")
        pdir, data = self._load(project)
        canvas = data.get("canvas_config", {})
        w, h = int(canvas.get("width", 1920)), int(canvas.get("height", 1080))
        fps = int(round(float(data.get("fps", 30.0))))

        v_lookup = {m["id"]: m for m in data["materials"].get("videos", [])}
        v_tracks = [t for t in data.get("tracks", []) if t.get("type") == "video" and t.get("segments")]
        if not v_tracks:
            raise RuntimeError("El proyecto no tiene clips de video o imagen para renderizar.")

        out_file = Path(output_path) if output_path else (PREVIEWS_DIR / f"{pdir.name}_preview.mp4")
        out_file.parent.mkdir(parents=True, exist_ok=True)
        tmp_dir = PREVIEWS_DIR / f"_tmp_{pdir.name}"
        if tmp_dir.exists():
            shutil.rmtree(tmp_dir, ignore_errors=True)
        tmp_dir.mkdir(parents=True, exist_ok=True)

        part_files: list[Path] = []
        for idx, seg in enumerate(v_tracks[0]["segments"]):
            mat = v_lookup.get(seg["material_id"])
            if not mat or not Path(mat["path"]).exists():
                continue
            part = tmp_dir / f"part_{idx:03d}.mp4"
            dur_s = max(0.1, us_to_sec(seg["target_timerange"]["duration"]))
            vf = f"scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,fps={fps},format=yuv420p"
            if mat.get("type") == "photo":
                cmd = [ffmpeg, "-y", "-loop", "1", "-t", str(dur_s), "-i", mat["path"], "-f", "lavfi", "-t", str(dur_s), "-i", "anullsrc=r=48000:cl=stereo", "-vf", vf, "-c:v", "libx264", "-preset", "veryfast", "-c:a", "aac", "-shortest", str(part)]
            else:
                s_start = us_to_sec((seg.get("source_timerange") or {}).get("start", 0))
                cmd = [ffmpeg, "-y", "-ss", str(s_start), "-t", str(dur_s), "-i", mat["path"], "-vf", vf, "-c:v", "libx264", "-preset", "veryfast", "-c:a", "aac", "-ar", "48000", "-ac", "2", str(part)]
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=180, creationflags=CREATE_NO_WINDOW)
            if r.returncode == 0 and part.exists():
                part_files.append(part)

        if not part_files:
            raise RuntimeError("No se pudo renderizar ningun segmento de video valido.")

        concat_txt = tmp_dir / "concat.txt"
        concat_txt.write_text("\n".join(f"file '{str(p).replace(chr(92), '/')}'" for p in part_files), encoding="utf-8")
        r_cat = subprocess.run(
            [ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c", "copy", str(out_file)],
            capture_output=True,
            text=True,
            timeout=180,
            creationflags=CREATE_NO_WINDOW,
        )
        shutil.rmtree(tmp_dir, ignore_errors=True)
        if r_cat.returncode != 0 or not out_file.exists():
            raise RuntimeError(f"Error concatenando vista previa: {r_cat.stderr[-400:]}")
        return {"rendered": True, "output_path": str(out_file), "size_bytes": out_file.stat().st_size, "clips_rendered": len(part_files)}
