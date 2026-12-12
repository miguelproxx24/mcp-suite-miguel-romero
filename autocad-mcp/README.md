# AutoCAD Local MCP Server

![Port](https://img.shields.io/badge/Port-8765-2563EB?style=flat-square)
![Tools](https://img.shields.io/badge/Tools-19-111827?style=flat-square)
![Engine](https://img.shields.io/badge/Engine-COM%20STA%20(pywin32)-111827?style=flat-square)
![OS](https://img.shields.io/badge/OS-Windows%2010%2F11-2563EB?style=flat-square)

> Parte de [Windows Local MCP Suite — Miguel Romero](../README.md)

Servidor **Model Context Protocol (MCP)** local para controlar **AutoCAD en tiempo real** desde agentes de IA (**Antigravity** y **OpenCode**). Permite diseñar planos 2D, diagramas eléctricos, ensambles mecánicos y piezas 3D imprimibles en FDM observando cada entidad aparecer en vivo dentro del espacio modelo de AutoCAD.

---

## Cómo Funciona

AutoCAD expone su API ActiveX/COM bajo el modelo **Single-Threaded Apartment (STA)** de Windows. Para evitar bloqueos y conflictos entre hilos asíncronos HTTP (`FastMCP` / `uvicorn`) y COM:

1. **`bridge.py`** crea un hilo trabajador dedicado (`AutoCAD-COM-STA`) inicializado con `pythoncom.CoInitialize()`.
2. Cada invocación de herramienta se encola de forma segura y se ejecuta con **reintentos automáticos** frente a errores de ocupación de AutoCAD (`HRESULT -2147418111` y `-2147417846`).
3. **`daemon.py`** supervisa el proceso en segundo plano sin ventana de consola (`CREATE_NO_WINDOW` y redirección `DEVNULL`), reiniciándolo automáticamente ante cierres inesperados.

---

## Requisitos Previos

- **Sistema operativo:** Windows 10 u 11 (64 bits).
- **AutoCAD de escritorio** con soporte ActiveX/COM (AutoCAD, Civil 3D, Mechanical o Architecture). *No compatible con AutoCAD Web.*
- **Python 3.11+:** [Descargar Python para Windows](https://www.python.org/downloads/windows/).
- **Gestor `uv`:** [Descargar / instalar uv](https://docs.astral.sh/uv/getting-started/installation/).
  ```powershell
  powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
  ```
- **Permisos equivalentes:** AutoCAD y el servidor MCP deben ejecutarse con el mismo nivel de privilegios (ambos usuario estándar o ambos administrador).

---

## Descarga

### Opción 1: Clonar toda la suite con Git (Recomendado)

```powershell
git clone https://github.com/miguelproxx24/mcp-suite-miguel-romero.git C:\dev\mcp-suite-miguel-romero
Set-Location C:\dev\mcp-suite-miguel-romero\autocad-mcp
```

### Opción 2: Descargar únicamente `autocad-mcp` (Sparse Checkout)

```powershell
git clone --filter=blob:none --sparse https://github.com/miguelproxx24/mcp-suite-miguel-romero.git C:\dev\mcp-suite-miguel-romero
Set-Location C:\dev\mcp-suite-miguel-romero
git sparse-checkout set autocad-mcp
Set-Location C:\dev\mcp-suite-miguel-romero\autocad-mcp
```

### Opción 3: Descargar ZIP desde GitHub

1. Descarga [`main.zip`](https://github.com/miguelproxx24/mcp-suite-miguel-romero/archive/refs/heads/main.zip).
2. Extrae el contenido en `C:\dev\mcp-suite-miguel-romero` y entra a `autocad-mcp\`.

---

## Instalación Paso a Paso

### 1. Crear el entorno e instalar dependencias

Desde `C:\dev\mcp-suite-miguel-romero\autocad-mcp`:

```powershell
uv sync
```

Dependencias instaladas (`pyproject.toml`): `fastmcp>=2.0.0`, `uvicorn>=0.30.0`, `starlette>=0.38.0` y `pywin32>=306`.

### 2. Probar el servidor en primer plano (opcional)

```powershell
.\.venv\Scripts\python.exe -m src.autocad_mcp.server --transport http
```

También soporta transporte `stdio` mediante `--transport stdio`.

Verifica en otra terminal:

```powershell
Invoke-RestMethod http://127.0.0.1:8765/health
```

Respuesta esperada: `{"status": "ok", "service": "autocad-local-mcp", "port": 8765}`.

### 3. Ejecutar de forma persistente y configurar autoinicio en Windows

```powershell
$Dir = (Get-Location).Path
$PythonW = Join-Path $Dir ".venv\Scripts\pythonw.exe"
$Startup = [Environment]::GetFolderPath("Startup")
$Wsh = New-Object -ComObject WScript.Shell
$Lnk = $Wsh.CreateShortcut("$Startup\AutoCAD-Local-MCP.lnk")
$Lnk.TargetPath = $PythonW
$Lnk.Arguments = "`"$Dir\daemon.py`""
$Lnk.WorkingDirectory = $Dir
$Lnk.Save()

Start-Process -FilePath $PythonW -ArgumentList "`"$Dir\daemon.py`"" -WorkingDirectory $Dir
Start-Sleep -Seconds 4
Invoke-RestMethod http://127.0.0.1:8765/health
```

### 4. Registrar en tu cliente MCP

- **Endpoint HTTP:** `http://127.0.0.1:8765/mcp`
- **Health Check:** `http://127.0.0.1:8765/health`

**Antigravity (`mcp_config.json`):**

```json
{
  "mcpServers": {
    "autocad": { "serverUrl": "http://127.0.0.1:8765/mcp" }
  }
}
```

**OpenCode (`~/.config/opencode/opencode.jsonc`):**

```json
{
  "mcp": {
    "servers": {
      "autocad": { "type": "remote", "url": "http://127.0.0.1:8765/mcp", "disabled": false }
    }
  }
}
```

---

## Catálogo de Herramientas (19)

| Categoría | Herramienta | Descripción |
| :--- | :--- | :--- |
| **Estado y Dibujo** | `get_autocad_status` | Verifica conexión COM, versión de AutoCAD, documento activo, capas y total de entidades. |
| | `new_drawing` | Crea un dibujo nuevo y configura `INSUNITS` (`mm`, `cm`, `m`, `in`, `ft`). |
| | `save_drawing` | Guarda el dibujo activo o ejecuta `SaveAs` si se especifica `file_path`. |
| | `set_layer` | Crea una capa con color ACI y opcionalmente la establece como capa activa. |
| **Primitivas 2D** | `draw_line` | Traza líneas 2D o 3D entre `start` y `end`. |
| | `draw_circle` | Crea círculos especificando centro y radio. |
| | `draw_polyline` | Dibuja polilíneas ligeras abiertas o cerradas (muros, marcos, tablas). |
| | `draw_text` | Inserta rótulos y textos con altura y ángulo de rotación. |
| **Sólidos 3D** | `create_box` | Genera cajas 3D centradas en `[x, y, z]`. |
| | `create_cylinder` | Genera cilindros 3D alineados a lo largo de los ejes `Z`, `X` o `Y`. |
| | `create_sphere` | Crea esferas 3D por centro y radio. |
| | `create_cone` | Crea conos 3D por centro, radio de base y altura. |
| | `create_torus` | Crea toroides/anillos 3D. |
| **Operaciones 3D** | `boolean_operation` | Ejecuta `union`, `subtract` o `intersect` entre dos sólidos usando sus `handles`. |
| | `transform_entity` | Traslada, rota en 3D (`X`, `Y`, `Z`) o cambia capa/color por `handle`. |
| **Inspección y Vista** | `list_entities` | Lista `handles`, tipos y capas de los objetos en el `ModelSpace`. |
| | `delete_entity` | Elimina un objeto por `handle` o limpia el dibujo con `clear_all=True`. |
| | `set_view` | Cambia vista (`top`, `front`, `se_iso`, etc.), estilo visual y aplica `ZoomExtents`. |
| | `send_command` | Envía comandos nativos directamente a la línea de comandos de AutoCAD. |

---

## Variables de Entorno Opcionales

- `AUTOCAD_MCP_HOST`: host de escucha (por defecto `127.0.0.1`).
- `AUTOCAD_MCP_PORT`: puerto HTTP (por defecto `8765`).

---

## Solución de Problemas

- **`ECONNREFUSED` en el puerto `8765`:** verifica que el demonio esté activo ejecutando `Invoke-RestMethod http://127.0.0.1:8765/health` o revisa `logs/autocad_mcp.log` y los logs del supervisor en `logs/`.
- **Error `No se detectó una instancia activa de AutoCAD`:** abre AutoCAD con al menos un dibujo nuevo y confirma que no esté corriendo como Administrador mientras el MCP corre como usuario normal.

---

## Autor

**Miguel Romero** *(Miguel Ángel Romero Córdova)* — [miguelromero.site](https://www.miguelromero.site/)  
Licencia **MIT**.
