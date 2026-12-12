# Visual Studio Local MCP Server

![Port](https://img.shields.io/badge/Port-8767-2563EB?style=flat-square)
![Tools](https://img.shields.io/badge/Tools-16-111827?style=flat-square)
![Stack](https://img.shields.io/badge/Stack-VS%202026%20%2B%20.NET%20SDK%2010-111827?style=flat-square)
![OS](https://img.shields.io/badge/OS-Windows%2010%2F11-2563EB?style=flat-square)

> Parte de [Windows Local MCP Suite — Miguel Romero](../README.md)

Servidor **Model Context Protocol (MCP)** local para integrar **Visual Studio Community 2026** y **.NET SDK 10** con **Antigravity** y **OpenCode**. Permite crear soluciones y proyectos C# / Visual Basic .NET (Console, WinForms, WPF, Web API, Class Library), gestionar paquetes NuGet, compilar con `dotnet` o `MSBuild`, ejecutar pruebas unitarias y abrir proyectos directamente en el IDE.

---

## Cómo Funciona

1. **Detección automática de entorno (`vs_engine.py`):** utiliza `vswhere.exe` para localizar instancias instaladas de Visual Studio (`devenv.exe`, `MSBuild.exe`) junto con las versiones disponibles de `.NET SDK` en el sistema.
2. **Operación estructurada sobre soluciones y proyectos:** ejecuta comandos `dotnet` y `MSBuild` sin ventanas emergentes (`CREATE_NO_WINDOW`), parsea errores y advertencias de compilación y permite lectura/escritura segura de archivos fuente (`.cs`, `.vb`, `.xaml`, `.csproj`, `.vbproj`).
3. **Ejecución persistente (`daemon.py`):** corre silenciosamente en `http://127.0.0.1:8767/mcp` con recuperación automática ante fallos.

---

## Requisitos Previos

- **Sistema operativo:** Windows 10 u 11 (64 bits).
- **Visual Studio Community 2026** (o 2022+) con cargas de trabajo de escritorio/web `.NET`: [Descargar Visual Studio](https://visualstudio.microsoft.com/downloads/).
- **.NET SDK 10** (o .NET 8+) disponible en el `PATH`: [Descargar .NET SDK](https://dotnet.microsoft.com/download).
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
Set-Location C:\dev\mcp-suite-miguel-romero\visualstudio-mcp
```

### Opción 2: Descargar únicamente `visualstudio-mcp` (Sparse Checkout)

```powershell
git clone --filter=blob:none --sparse https://github.com/miguelproxx24/mcp-suite-miguel-romero.git C:\dev\mcp-suite-miguel-romero
Set-Location C:\dev\mcp-suite-miguel-romero
git sparse-checkout set visualstudio-mcp
Set-Location C:\dev\mcp-suite-miguel-romero\visualstudio-mcp
```

### Opción 3: Descargar ZIP desde GitHub

1. Descarga [`main.zip`](https://github.com/miguelproxx24/mcp-suite-miguel-romero/archive/refs/heads/main.zip).
2. Extrae el contenido en `C:\dev\mcp-suite-miguel-romero` y entra a `visualstudio-mcp\`.

---

## Instalación Paso a Paso

### 1. Instalar dependencias

Desde `C:\dev\mcp-suite-miguel-romero\visualstudio-mcp`:

```powershell
uv sync
```

Dependencias instaladas (`pyproject.toml`): `fastmcp>=2.0.0`, `uvicorn>=0.30.0` y `starlette>=0.38.0`.

### 2. Probar el servidor en primer plano (opcional)

```powershell
.\.venv\Scripts\python.exe -m src.visualstudio_mcp.server --transport http
```

También soporta transporte `stdio` mediante `--transport stdio`.

Verifica en otra terminal:

```powershell
Invoke-RestMethod http://127.0.0.1:8767/health
```

Respuesta esperada: `{"status": "ok", "service": "visualstudio-local-mcp", "port": 8767}`.

### 3. Iniciar en segundo plano y registrar en Inicio de Windows (`Startup`)

```powershell
$Dir = (Get-Location).Path
$PythonW = Join-Path $Dir ".venv\Scripts\pythonw.exe"
$Startup = [Environment]::GetFolderPath("Startup")
$Wsh = New-Object -ComObject WScript.Shell
$Lnk = $Wsh.CreateShortcut("$Startup\VisualStudio-Local-MCP.lnk")
$Lnk.TargetPath = $PythonW
$Lnk.Arguments = "`"$Dir\daemon.py`""
$Lnk.WorkingDirectory = $Dir
$Lnk.Save()

Start-Process -FilePath $PythonW -ArgumentList "`"$Dir\daemon.py`"" -WorkingDirectory $Dir
Start-Sleep -Seconds 4
Invoke-RestMethod http://127.0.0.1:8767/health
```

### 4. Registrar en tu cliente MCP

- **Endpoint HTTP:** `http://127.0.0.1:8767/mcp`
- **Health Check:** `http://127.0.0.1:8767/health`

**Antigravity (`mcp_config.json`):**

```json
{
  "mcpServers": {
    "visualstudio": { "serverUrl": "http://127.0.0.1:8767/mcp" }
  }
}
```

**OpenCode (`~/.config/opencode/opencode.jsonc`):**

```json
{
  "mcp": {
    "servers": {
      "visualstudio": { "type": "remote", "url": "http://127.0.0.1:8767/mcp", "disabled": false }
    }
  }
}
```

---

## Catálogo de Herramientas (16)

| Categoría | Herramienta | Descripción |
| :--- | :--- | :--- |
| **Entorno y Plantillas** | `get_visualstudio_status` | Detecta Visual Studio, `devenv.exe`, `MSBuild.exe` y SDKs `.NET` instalados. |
| | `list_templates` | Lista las plantillas disponibles de `dotnet new`. |
| | `list_workspaces` | Lista soluciones y proyectos dentro del directorio de workspaces. |
| **Soluciones y Proyectos** | `create_solution` | Crea una solución `.sln` nueva en una carpeta organizada. |
| | `create_project` | Genera proyectos C# o VB.NET (`console`, `winforms`, `wpf`, `webapi`, `classlib`) y los enlaza a una solución. |
| | `inspect_project` | Analiza archivos `.csproj`/`.vbproj` (SDK, `TargetFramework`, paquetes NuGet y referencias). |
| **Archivos Fuente** | `list_project_files` | Enumera archivos del proyecto ignorando `bin`, `obj`, `.vs` y `.git`. |
| | `read_source_file` | Lee archivos fuente con numeración de líneas y rango opcional. |
| | `write_source_file` | Crea o actualiza archivos de código o configuración en UTF-8. |
| | `delete_source_file` | Elimina un archivo específico del proyecto. |
| **Paquetes y Compilación** | `manage_nuget_package` | Agrega o elimina paquetes NuGet con versión opcional. |
| | `restore_dependencies` | Ejecuta `dotnet restore` sobre un proyecto o solución. |
| | `build_project` | Compila con `dotnet build` o `MSBuild` devolviendo listas limpias de errores y advertencias. |
| **Ejecución e IDE** | `run_tests` | Ejecuta suites de pruebas con `dotnet test` y filtro opcional. |
| | `run_project` | Ejecuta aplicaciones de consola (capturando salida) o apps de escritorio (`detached=True`). |
| | `open_in_visual_studio` | Abre la solución, proyecto o archivo directamente en Visual Studio (`devenv.exe`). |

---

## Variables de Entorno Opcionales

- `VISUALSTUDIO_MCP_HOST`: host de escucha (por defecto `127.0.0.1`).
- `VISUALSTUDIO_MCP_PORT`: puerto HTTP (por defecto `8767`).
- `VISUALSTUDIO_WORKSPACES_DIR`: carpeta predeterminada de soluciones y proyectos (por defecto `./workspaces`).

---

## Solución de Problemas

- **`dotnet` no encontrado:** verifica con `dotnet --info` que el SDK esté en el `PATH` del sistema y reinicia la terminal o el demonio.
- **No se detecta `devenv.exe` o `MSBuild.exe`:** confirma que Visual Studio tenga instalada al menos la carga de trabajo de desarrollo de escritorio `.NET` o ASP.NET.
- **Logs:** revisa `logs/` dentro de `visualstudio-mcp/`.

---

## Autor

**Miguel Romero** *(Miguel Ángel Romero Córdova)* — [miguelromero.site](https://www.miguelromero.site/)  
Licencia **MIT**.
