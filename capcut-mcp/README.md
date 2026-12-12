# CapCut Desktop Local MCP Server

![Port](https://img.shields.io/badge/Port-8768-2563EB?style=flat-square)
![Tools](https://img.shields.io/badge/Tools-26-111827?style=flat-square)
![Engine](https://img.shields.io/badge/Engine-Draft%20JSON%20%2B%20FFmpeg-111827?style=flat-square)
![OS](https://img.shields.io/badge/OS-Windows%2010%2F11-2563EB?style=flat-square)

> Parte de [Windows Local MCP Suite — Miguel Romero](../README.md)

Servidor **Model Context Protocol (MCP)** multipista para **CapCut Desktop en Windows**. Permite que agentes de IA (**Antigravity** y **OpenCode**) creen proyectos, organicen pistas de video/imagen/audio/texto, realicen cortes exactos al microsegundo, animen keyframes, importen subtítulos `.srt`, ajusten color y exporten vistas previas MP4 directamente sobre los borradores locales de CapCut.

---

## Cómo Funciona

CapCut Desktop gestiona cada proyecto dentro de `%LOCALAPPDATA%\CapCut\User Data\Projects\com.lveditor.draft\` utilizando archivos JSON planos (`draft_content.json`, `draft_meta_info.json` y el índice global `root_meta_info.json`) con marcas de tiempo en **microsegundos** ($1\text{ s} = 1{,}000{,}000\ \mu\text{s}$).

- **`media_probe.py`:** inspecciona metadatos reales de videos, audios e imágenes (resolución, duración exacta, FPS y pistas) usando `ffprobe` o `imageio-ffmpeg` integrado, evitando clips rotos o desincronizados.
- **`draft_schema.py` y `draft_engine.py`:** construyen y sincronizan pistas, segmentos, transformaciones, velocidad, transiciones, keyframes, ajustes de color y metadatos globales de CapCut.
- **Respaldos automáticos (`backups/`):** antes de cada modificación se guarda un snapshot con fecha y hora para deshacer cualquier cambio con `backup_or_restore_project`.
- **`capcut_app.py`:** controla la apertura y reinicio limpio de `CapCut.exe` para recargar la línea de tiempo editada por la IA.

---

## Requisitos Previos

- **Sistema operativo:** Windows 10 u 11 (64 bits).
- **CapCut Desktop para Windows:** [Descargar CapCut Desktop](https://www.capcut.com/) (probado en v9.7–v9.9 con borradores JSON planos).
- **Python 3.11+:** [Descargar Python para Windows](https://www.python.org/downloads/windows/).
- **Gestor `uv`:** [Descargar / instalar uv](https://docs.astral.sh/uv/getting-started/installation/).
  ```powershell
  powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
  ```
- *FFmpeg viene incluido automáticamente a través de `imageio-ffmpeg` al ejecutar `uv sync`.*

---

## Descarga

### Opción 1: Clonar toda la suite con Git (Recomendado)

```powershell
git clone https://github.com/miguelproxx24/mcp-suite-miguel-romero.git C:\dev\mcp-suite-miguel-romero
Set-Location C:\dev\mcp-suite-miguel-romero\capcut-mcp
```

### Opción 2: Descargar únicamente `capcut-mcp` (Sparse Checkout)

```powershell
git clone --filter=blob:none --sparse https://github.com/miguelproxx24/mcp-suite-miguel-romero.git C:\dev\mcp-suite-miguel-romero
Set-Location C:\dev\mcp-suite-miguel-romero
git sparse-checkout set capcut-mcp
Set-Location C:\dev\mcp-suite-miguel-romero\capcut-mcp
```

### Opción 3: Descargar ZIP desde GitHub

1. Descarga [`main.zip`](https://github.com/miguelproxx24/mcp-suite-miguel-romero/archive/refs/heads/main.zip).
2. Extrae el contenido en `C:\dev\mcp-suite-miguel-romero` y entra a `capcut-mcp\`.

---

## Instalación Paso a Paso

### 1. Instalar dependencias

Desde `C:\dev\mcp-suite-miguel-romero\capcut-mcp`:

```powershell
uv sync
```

Dependencias instaladas (`pyproject.toml`): `fastmcp>=2.0.0`, `uvicorn>=0.30.0`, `starlette>=0.38.0`, `pillow>=10.0.0` e `imageio-ffmpeg>=0.5.1`.

### 2. Probar el servidor en primer plano (opcional)

```powershell
.\.venv\Scripts\python.exe -m src.capcut_mcp.server --transport http
```

También soporta transporte `stdio` mediante `--transport stdio`.

Verifica en otra terminal:

```powershell
Invoke-RestMethod http://127.0.0.1:8768/health
```

Respuesta esperada: `{"status": "ok", "service": "capcut-local-mcp", "port": 8768}`.

### 3. Iniciar el supervisor en segundo plano y configurar Startup

```powershell
$Dir = (Get-Location).Path
$PythonW = Join-Path $Dir ".venv\Scripts\pythonw.exe"
$Startup = [Environment]::GetFolderPath("Startup")
$Wsh = New-Object -ComObject WScript.Shell
$Lnk = $Wsh.CreateShortcut("$Startup\CapCut-Local-MCP.lnk")
$Lnk.TargetPath = $PythonW
$Lnk.Arguments = "`"$Dir\daemon.py`""
$Lnk.WorkingDirectory = $Dir
$Lnk.Save()

Start-Process -FilePath $PythonW -ArgumentList "`"$Dir\daemon.py`"" -WorkingDirectory $Dir
Start-Sleep -Seconds 4
Invoke-RestMethod http://127.0.0.1:8768/health
```

### 4. Registrar en tu cliente MCP

- **Endpoint HTTP:** `http://127.0.0.1:8768/mcp`
- **Health Check:** `http://127.0.0.1:8768/health`

**Antigravity (`mcp_config.json`):**

```json
{
  "mcpServers": {
    "capcut": { "serverUrl": "http://127.0.0.1:8768/mcp" }
  }
}
```

**OpenCode (`~/.config/opencode/opencode.jsonc`):**

```json
{
  "mcp": {
    "servers": {
      "capcut": { "type": "remote", "url": "http://127.0.0.1:8768/mcp", "disabled": false }
    }
  }
}
```

### 5. Recomendación de uso con CapCut Desktop

Mantén **CapCut Desktop cerrado** mientras el agente realiza ediciones en lote (o indícale llamar a `open_or_reload_capcut(restart_if_running=True)` al finalizar). Esto evita que la caché en memoria de CapCut sobrescriba el `draft_content.json` recién editado.

---

## Catálogo de Herramientas (26)

| Categoría | Herramienta | Descripción |
| :--- | :--- | :--- |
| **Entorno y Proyectos (6)** | `get_capcut_status` | Verifica instalación, versiones, carpeta de drafts, proceso activo y FFmpeg. |
| | `list_projects` | Lista borradores locales ordenados por modificación reciente. |
| | `create_project` | Crea un proyecto nuevo con presets (`16:9`, `9:16`, `1:1`, `4:5`, `4k`) y FPS. |
| | `inspect_project` | Inspecciona pistas, segmentos, duraciones, velocidad, volumen y keyframes. |
| | `backup_or_restore_project` | Crea, lista o restaura snapshots automáticos de `draft_content.json`. |
| | `open_or_reload_capcut` | Abre o reinicia CapCut Desktop para refrescar los cambios en pantalla. |
| **Medios y Timeline (6)** | `probe_media` | Analiza archivos locales de video, imagen o audio antes de importarlos. |
| | `add_track` | Añade pistas (`video`, `audio`, `text`, `effect`, `filter`, `sticker`). |
| | `add_video_clip` | Inserta clips de video con recorte de origen, velocidad y volumen. |
| | `add_image_clip` | Inserta imágenes, logos u overlays con duración, escala y posición. |
| | `split_clip` | Divide un segmento exactamente en el segundo indicado del timeline. |
| | `edit_or_delete_clip` | Recorta (`trim`), mueve (`move`) o elimina (`delete` con `ripple` opcional). |
| **Transformación y Animación (5)** | `set_clip_transform` | Ajusta escala, posición X/Y, rotación, opacidad y volteo horizontal/vertical. |
| | `set_clip_speed` | Cambia velocidad (`0.1x`–`10.0x`) recalculando la duración del clip. |
| | `add_keyframe` | Crea keyframes animados (`scale_x/y`, `position_x/y`, `rotation`, `opacity`, `volume`). |
| | `set_canvas_background` | Configura fondo sólido HEX o desenfoque (`blur`) para formatos verticales. |
| | `add_transition` | Agrega transiciones entre segmentos con duración personalizada. |
| **Audio y Mezcla (3)** | `add_audio_clip` | Añade música, locuciones o SFX con volumen y `fade_in`/`fade_out`. |
| | `set_audio_properties` | Ajusta volumen, silencio y fundidos en cualquier clip de audio o video. |
| | `extract_audio_from_video` | Extrae audio a WAV 48 kHz en una pista dedicada y silencia el clip original. |
| **Texto y Subtítulos (3)** | `add_text_overlay` | Inserta títulos y rótulos con tipografía, color HEX, borde y caja de fondo. |
| | `import_srt_subtitles` | Importa subtítulos masivos desde `.srt` o listas estructuradas. |
| | `update_text_clip` | Edita texto, tamaño, color o posición de un clip de texto existente. |
| **Color, Efectos y Preview (3)** | `set_color_adjustments` | Aplica brillo, contraste, saturación, temperatura y nitidez (`-1.0` a `1.0`). |
| | `add_visual_effect_or_filter` | Inserta pistas y rangos de efectos visuales o filtros con intensidad. |
| | `render_preview_mp4` | Genera una vista previa rápida en MP4 de la pista principal vía FFmpeg. |

---

## Variables de Entorno Opcionales

- `CAPCUT_MCP_HOST`: host de escucha (por defecto `127.0.0.1`).
- `CAPCUT_MCP_PORT`: puerto HTTP (por defecto `8768`).
- `CAPCUT_ROOT`: carpeta raíz de instalación de CapCut (por defecto `%LOCALAPPDATA%\CapCut`).
- `CAPCUT_EXE`: ruta al ejecutable `CapCut.exe`.
- `CAPCUT_DRAFTS_DIR`: ruta a la carpeta `com.lveditor.draft` de borradores locales.

---

## Solución de Problemas

- **Los cambios no se ven en CapCut si ya estaba abierto:** cierra CapCut y ejecuta `open_or_reload_capcut(restart_if_running=True)` para que recargue el borrador desde disco.
- **Necesitas deshacer una edición:** usa `backup_or_restore_project` para listar y restaurar el snapshot automático guardado en `backups/`.
- **Logs y vistas previas:** consulta `logs/` y `previews/` dentro de `capcut-mcp/`.

---

## Autor

**Miguel Romero** *(Miguel Ángel Romero Córdova)* — [miguelromero.site](https://www.miguelromero.site/)  
Licencia **MIT**.
