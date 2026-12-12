from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

from PIL import Image

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif", ".tif", ".tiff"}
AUDIO_EXTS = {".mp3", ".wav", ".aac", ".m4a", ".flac", ".ogg", ".opus", ".wma"}
VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v", ".ts", ".flv", ".wmv"}
CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)


def get_ffmpeg_exe() -> str | None:
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None


def get_ffprobe_exe() -> str | None:
    return shutil.which("ffprobe")


def sec_to_us(seconds: float) -> int:
    return max(0, int(round(float(seconds) * 1_000_000)))


def us_to_sec(us: int) -> float:
    return round(int(us) / 1_000_000.0, 4)


def probe_media_file(file_path: str | Path) -> dict[str, Any]:
    path = Path(file_path).resolve()
    if not path.exists():
        raise FileNotFoundError(f"No existe el archivo multimedia: {path}")

    ext = path.suffix.lower()
    size_bytes = path.stat().st_size

    if ext in IMAGE_EXTS:
        with Image.open(path) as img:
            w, h = img.size
        return {
            "path": str(path),
            "name": path.name,
            "media_type": "photo",
            "width": int(w),
            "height": int(h),
            "duration_sec": 5.0,
            "duration_us": 5_000_000,
            "fps": 0.0,
            "has_video": True,
            "has_audio": False,
            "size_bytes": size_bytes,
        }

    ffprobe = get_ffprobe_exe()
    if ffprobe:
        res = subprocess.run(
            [ffprobe, "-v", "quiet", "-print_format", "json", "-show_format", "-show_streams", str(path)],
            capture_output=True,
            text=True,
            timeout=20,
            creationflags=CREATE_NO_WINDOW,
        )
        if res.returncode == 0 and res.stdout.strip():
            data = json.loads(res.stdout)
            streams = data.get("streams", [])
            fmt = data.get("format", {})
            v_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
            a_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)
            dur_s = float(fmt.get("duration") or (v_stream or a_stream or {}).get("duration") or 5.0)
            fps = 30.0
            if v_stream and v_stream.get("r_frame_rate") and "/" in str(v_stream["r_frame_rate"]):
                num, den = str(v_stream["r_frame_rate"]).split("/", 1)
                if float(den) > 0:
                    fps = round(float(num) / float(den), 3)
            mtype = "video" if (v_stream and ext not in AUDIO_EXTS) else "audio"
            return {
                "path": str(path),
                "name": path.name,
                "media_type": mtype,
                "width": int(v_stream.get("width", 0)) if v_stream else 0,
                "height": int(v_stream.get("height", 0)) if v_stream else 0,
                "duration_sec": round(dur_s, 4),
                "duration_us": sec_to_us(dur_s),
                "fps": fps if mtype == "video" else 0.0,
                "has_video": v_stream is not None,
                "has_audio": a_stream is not None,
                "size_bytes": size_bytes,
            }

    ffmpeg = get_ffmpeg_exe()
    if not ffmpeg:
        raise RuntimeError("No se encontro ffmpeg ni ffprobe para analizar el archivo multimedia.")

    res = subprocess.run(
        [ffmpeg, "-hide_banner", "-i", str(path)],
        capture_output=True,
        text=True,
        timeout=20,
        creationflags=CREATE_NO_WINDOW,
    )
    info = res.stderr or ""
    dur_s = 5.0
    m_dur = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", info)
    if m_dur:
        dur_s = int(m_dur.group(1)) * 3600 + int(m_dur.group(2)) * 60 + float(m_dur.group(3))

    has_video = bool(re.search(r"Stream #.*Video:", info)) and ext not in AUDIO_EXTS
    has_audio = bool(re.search(r"Stream #.*Audio:", info))
    width, height, fps = 0, 0, 0.0
    if has_video:
        m_v = re.search(r"Video:.*?,\s*(\d{2,5})x(\d{2,5})", info)
        if m_v:
            width, height = int(m_v.group(1)), int(m_v.group(2))
        m_fps = re.search(r"(\d+(?:\.\d+)?)\s*fps", info)
        if m_fps:
            fps = float(m_fps.group(1))

    mtype = "video" if has_video else ("audio" if (has_audio or ext in AUDIO_EXTS) else "video")
    return {
        "path": str(path),
        "name": path.name,
        "media_type": mtype,
        "width": width,
        "height": height,
        "duration_sec": round(dur_s, 4),
        "duration_us": sec_to_us(dur_s),
        "fps": fps,
        "has_video": has_video,
        "has_audio": has_audio,
        "size_bytes": size_bytes,
    }
