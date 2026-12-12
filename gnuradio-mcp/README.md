# GNU Radio Local MCP Server + Live GTK3 Bridge

![MCP Port](https://img.shields.io/badge/MCP%20Port-8766-2563EB?style=flat-square)
![Live Port](https://img.shields.io/badge/Live%20GTK3%20Port-8769-2563EB?style=flat-square)
![Tools](https://img.shields.io/badge/Tools-31%20(16%20File%20%2B%2015%20Live)-111827?style=flat-square)
![Backend](https://img.shields.io/badge/Backend-radioconda%20%2F%20GRC%203.10-111827?style=flat-square)

> Parte de [Windows Local MCP Suite — Miguel Romero](../README.md)

Servidor **Model Context Protocol (MCP)** avanzado para **GNU Radio Companion** en Windows (`radioconda`). Combina un motor completo de edición de archivos `.grc` con un **puente gráfico en vivo GTK3 (`live_grc.py`)** que permite ver a la IA insertar bloques, configurar parámetros, cablear puertos, ordenar el lienzo y ejecutar flowgraphs en tiempo real frente a tus ojos.

---

## Cómo Funciona

El servidor opera con una arquitectura dual diseñada para ingeniería de radiofrecuencia y SDR (HackRF One, RTL-SDR, ADALM-PLUTO, SDRplay):

1. **Servidor MCP principal (`127.0.0.1:8766/mcp`):**
   - Indexa el catálogo completo de bloques `.block.yml` de tu instalación de `radioconda`.
   - Detecta equipos SDR vía `SoapySDRUtil`.
   - Permite crear, modificar, compilar (`grcc`) y ejecutar archivos `.grc` en modo headless o estándar.
2. **Puente Gráfico en Vivo (`live_grc.py` en `127.0.0.1:8769`):**
   - Lanza GNU Radio Companion inyectando un servidor HTTP interno dentro del proceso GTK3.
   - Encola cada acción de edición en el hilo gráfico principal mediante `GLib.idle_add`, refrescando el canvas, el historial de deshacer y el estado de los botones **Generar (F5)** y **Ejecutar (F6)** en tiempo real.

---

## Requisitos Previos

- **Sistema operativo:** Windows 10 u 11 (64 bits).
- **GNU Radio 3.10+** instalado mediante [`radioconda`](https://github.com/ryanvolz/radioconda/releases) (por defecto en `%USERPROFILE%\radioconda`, personalizable con `RADIOCONDA_DIR`).
- **Python 3.11+:** [Descargar Python para Windows](https://www.python.org/downloads/windows/).
- **Gestor `uv`:** [Descargar / instalar uv](https://docs.astral.sh/uv/getting-started/installation/).
  ```powershell
  powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
  ```

---

## Descarga

### Opción 1: Clonar toda la suite con Git (Recomendado)

```powershell
git clone https://github.com/miguelproxx24/mcp-suite-miguel-romero.git C:\dev\mcp-suite-miguel-romero
Set-Location C:\dev\mcp-suite-miguel-romero\gnuradio-mcp
```

### Opción 2: Descargar únicamente `gnuradio-mcp` (Sparse Checkout)

```powershell
git clone --filter=blob:none --sparse https://github.com/miguelproxx24/mcp-suite-miguel-romero.git C:\dev\mcp-suite-miguel-romero
Set-Location C:\dev\mcp-suite-miguel-romero
git sparse-checkout set gnuradio-mcp
Set-Location C:\dev\mcp-suite-miguel-romero\gnuradio-mcp
```

### Opción 3: Descargar ZIP desde GitHub

1. Descarga [`main.zip`](https://github.com/miguelproxx24/mcp-suite-miguel-romero/archive/refs/heads/main.zip).
2. Extrae el contenido en `C:\dev\mcp-suite-miguel-romero` y entra a `gnuradio-mcp\`.

---

## Instalación Paso a Paso

### 1. Instalar dependencias del servidor MCP

Desde `C:\dev\mcp-suite-miguel-romero\gnuradio-mcp`:

```powershell
uv sync
```

Dependencias instaladas (`pyproject.toml`): `fastmcp>=2.0.0`, `uvicorn>=0.30.0`, `starlette>=0.38.0` y `pyyaml>=6.0.1`.

### 2. Probar el servidor en primer plano (opcional)

```powershell
.\.venv\Scripts\python.exe -m src.gnuradio_mcp.server --transport http
```

También soporta transporte `stdio` mediante `--transport stdio`.

Verifica en otra terminal:

```powershell
Invoke-RestMethod http://127.0.0.1:8766/health
```

Respuesta esperada: `{"status": "ok", "service": "gnuradio-local-mcp", "port": 8766}`.

### 3. Configurar el inicio automático del servidor MCP (`8766`)

```powershell
$Dir = (Get-Location).Path
$PythonW = Join-Path $Dir ".venv\Scripts\pythonw.exe"
$Startup = [Environment]::GetFolderPath("Startup")
$Wsh = New-Object -ComObject WScript.Shell
$Lnk = $Wsh.CreateShortcut("$Startup\GNURadio-Local-MCP.lnk")
$Lnk.TargetPath = $PythonW
$Lnk.Arguments = "`"$Dir\daemon.py`""
$Lnk.WorkingDirectory = $Dir
$Lnk.Save()

Start-Process -FilePath $PythonW -ArgumentList "`"$Dir\daemon.py`"" -WorkingDirectory $Dir
Start-Sleep -Seconds 4
Invoke-RestMethod http://127.0.0.1:8766/health
```

### 4. Crear acceso directo en el Escritorio para **GNU Radio Live (MCP)**

```powershell
$Dir = (Get-Location).Path
$Desktop = [Environment]::GetFolderPath("Desktop")
$Wsh = New-Object -ComObject WScript.Shell
$Lnk = $Wsh.CreateShortcut("$Desktop\GNU Radio Live (MCP).lnk")
$Lnk.TargetPath = Join-Path $env:USERPROFILE "radioconda\pythonw.exe"
$Lnk.Arguments = "`"$Dir\live_grc.py`""
$Lnk.WorkingDirectory = $Dir
$Lnk.Save()
```

### 5. Registrar en tu cliente MCP

- **Endpoint HTTP:** `http://127.0.0.1:8766/mcp`
- **Health Check MCP:** `http://127.0.0.1:8766/health`
- **Estado Live Bridge:** `http://127.0.0.1:8769/status`

**Antigravity (`mcp_config.json`):**

```json
{
  "mcpServers": {
    "gnuradio": { "serverUrl": "http://127.0.0.1:8766/mcp" }
  }
}
```

**OpenCode (`~/.config/opencode/opencode.jsonc`):**

```json
{
  "mcp": {
    "servers": {
      "gnuradio": { "type": "remote", "url": "http://127.0.0.1:8766/mcp", "disabled": false }
    }
  }
}
```

### 6. Flujo de trabajo en vivo (Pantalla Dividida)

1. Abre **GNU Radio Live (MCP)** desde tu Escritorio (o deja que el agente llame a `live_launch_grc`).
2. Coloca GNU Radio Companion en una mitad de la pantalla y **Antigravity / OpenCode** en la otra.
3. Pide al agente diseñar en modo en vivo (`live_*`): verificará tu pestaña activa con `live_get_status` y construirá cada bloque y cable en tiempo real.

---

## Catálogo de Herramientas (31)

### Modo Archivo `.grc` y Entorno SDR (16 herramientas)

| Herramienta | Descripción |
| :--- | :--- |
| `get_gnuradio_status` | Verifica `radioconda`, versión de GNU Radio, rutas y bloques indexados. |
| `list_sdr_devices` | Lista dispositivos SDR físicos conectados vía `SoapySDRUtil --find`. |
| `search_blocks` | Busca bloques en el catálogo local de GNU Radio por nombre, ID o categoría. |
| `get_block_info` | Consulta parámetros, valores por defecto, puertos y documentación de un bloque. |
| `list_flowgraphs` | Lista archivos `.grc` disponibles en `flowgraphs/`. |
| `create_flowgraph` | Crea un nuevo archivo `.grc` con `options` y `samp_rate`. |
| `inspect_flowgraph` | Lee bloques, parámetros y conexiones de un `.grc`. |
| `add_block` | Inserta un bloque en un archivo `.grc` en `(x, y)`. |
| `update_block` | Modifica parámetros o coordenadas de un bloque en un `.grc`. |
| `remove_block` | Elimina un bloque y sus conexiones asociadas del `.grc`. |
| `connect_blocks` | Conecta puertos entre dos bloques en un `.grc`. |
| `disconnect_blocks` | Elimina una conexión específica en un `.grc`. |
| `compile_flowgraph` | Compila el `.grc` a Python con `grcc`. |
| `open_in_grc` | Abre un `.grc` en GNU Radio Companion. |
| `run_flowgraph` | Compila y ejecuta un `.grc` con el intérprete de `radioconda`. |
| `stop_flowgraph` | Detiene un flowgraph lanzado por el servidor MCP. |

### Modo Gráfico en Vivo GTK3 (15 herramientas)

| Herramienta | Descripción |
| :--- | :--- |
| `live_get_status` | Detecta ventana abierta, pestaña activa, bloques, conexiones y errores en rojo. |
| `live_launch_grc` | Lanza GNU Radio Live o abre un `.grc` en una pestaña nueva. |
| `live_new_tab` | Abre una pestaña limpia en GNU Radio Companion. |
| `live_add_block` | Inserta y dibuja un bloque en vivo sobre el lienzo activo. |
| `live_update_block` | Actualiza parámetros o coordenadas en tiempo real (incluidos `options` y `samp_rate`). |
| `live_move_block` | Mueve un bloque a coordenadas `(x, y)` exactas en vivo. |
| `live_connect` | Traza el cable entre dos bloques en tiempo real. |
| `live_disconnect` | Desconecta un cable existente en el lienzo activo. |
| `live_remove_block` | Elimina un bloque en vivo. |
| `live_clear_canvas` | Limpia el lienzo preservando `options` y opcionalmente `samp_rate`. |
| `live_auto_layout` | Organiza automáticamente todos los bloques por niveles topológicos en columnas limpias. |
| `live_save` | Guarda el archivo activo y actualiza el título de la pestaña. |
| `live_generate` | Valida el flowgraph, sincroniza la barra y genera el código Python (`F5`). |
| `live_execute` | Ejecuta el diagrama directamente desde GNU Radio Companion (`F6`). |
| `live_stop` | Detiene la ejecución activa dentro de GNU Radio Companion. |

---

## Variables de Entorno Opcionales

- `RADIOCONDA_DIR`: ruta de instalación de `radioconda` (por defecto `%USERPROFILE%\radioconda`).
- `GNURADIO_MCP_HOST`: host de escucha del servidor MCP (por defecto `127.0.0.1`).
- `GNURADIO_MCP_PORT`: puerto del servidor MCP (por defecto `8766`).
- `GRC_LIVE_HOST`: host del puente GTK3 en vivo (por defecto `127.0.0.1`).
- `GRC_LIVE_PORT`: puerto del puente GTK3 en vivo (por defecto `8769`).
- `GRC_LIVE_URL`: URL completa del puente GTK3 en vivo (por defecto `http://127.0.0.1:8769`).
- `GNURADIO_FLOWGRAPHS_DIR`: carpeta predeterminada de flowgraphs (por defecto `./flowgraphs`).

---

## Solución de Problemas

- **No se detecta `radioconda`:** define la variable de entorno `RADIOCONDA_DIR` apuntando a tu carpeta raíz de `radioconda` y reinicia el demonio.
- **Las herramientas `live_*` indican que no hay instancia gráfica activa:** abre **GNU Radio Live (MCP)** desde el acceso directo o invoca `live_launch_grc` para iniciar la ventana con el puente HTTP en `127.0.0.1:8769`.
- **Logs:** consulta `logs/` dentro de `gnuradio-mcp/`.

---

## Autor

**Miguel Romero** *(Miguel Ángel Romero Córdova)* — [miguelromero.site](https://www.miguelromero.site/)  
Licencia **MIT**.
