# Windows Local MCP Suite — Miguel Romero

![Platform](https://img.shields.io/badge/Platform-Windows%2010%2F11%20x64-111827?style=flat-square&logo=windows)
![Python](https://img.shields.io/badge/Python-3.11%2B-2563EB?style=flat-square&logo=python&logoColor=white)
![Protocol](https://img.shields.io/badge/Protocol-MCP%20(FastMCP)-2563EB?style=flat-square)
![Tools](https://img.shields.io/badge/Tools-92%20Native%20Tools-111827?style=flat-square)
![License](https://img.shields.io/badge/License-MIT-111827?style=flat-square)

Colección profesional de **4 servidores Model Context Protocol (MCP)** locales para Windows, diseñados para operar en paralelo de forma persistente y silenciosa con **Antigravity** y **OpenCode**. Permite que agentes de inteligencia artificial controlen aplicaciones de escritorio de ingeniería, telecomunicaciones, desarrollo de software y edición multimedia en tiempo real.

---

## Arquitectura del Ecosistema

| Servidor MCP | Carpeta | Puerto HTTP | Herramientas | Motor de Integración | Documentación |
| :--- | :--- | :---: | :---: | :--- | :--- |
| **AutoCAD MCP** | [`autocad-mcp/`](./autocad-mcp/) | `8765` | **19** | Automatización ActiveX/COM en hilo dedicado STA (`pywin32`) | [Ver README](./autocad-mcp/README.md) |
| **GNU Radio MCP + Live** | [`gnuradio-mcp/`](./gnuradio-mcp/) | `8766` (Live: `8769`) | **31** | Motor YAML `.grc` + puente gráfico GTK3 en vivo (`radioconda`) | [Ver README](./gnuradio-mcp/README.md) |
| **Visual Studio MCP** | [`visualstudio-mcp/`](./visualstudio-mcp/) | `8767` | **16** | Visual Studio Community 2026 (`devenv`/`MSBuild`) + `.NET SDK 10` | [Ver README](./visualstudio-mcp/README.md) |
| **CapCut Desktop MCP** | [`capcut-mcp/`](./capcut-mcp/) | `8768` | **26** | Edición multipista de borradores JSON locales + `imageio-ffmpeg` | [Ver README](./capcut-mcp/README.md) |

**Total acumulado:** `92` herramientas locales operando simultáneamente sobre `http://127.0.0.1:8765–8768/mcp`, con supervisión automática (`daemon.py`) y autoinicio en Windows.

---

## Estructura del Repositorio

```text
mcp-suite-miguel-romero/
├── autocad-mcp/             # Servidor MCP 2D/3D para AutoCAD (puerto 8765)
├── gnuradio-mcp/            # Servidor MCP .grc + puente GTK3 en vivo (puertos 8766 y 8769)
├── visualstudio-mcp/        # Servidor MCP para Visual Studio 2026 y .NET (puerto 8767)
├── capcut-mcp/              # Servidor MCP multipista para CapCut Desktop (puerto 8768)
├── scripts/
│   ├── install_all.ps1      # Instala entornos virtuales (uv sync) y accesos directos en Startup
│   ├── start_all.ps1        # Inicia o reinicia los 4 demonios en segundo plano
│   ├── health_check.ps1     # Verifica /health en todos los puertos locales (8765–8769)
│   └── register_clients.ps1 # Registra los 4 servidores en Antigravity y OpenCode
├── .gitignore
├── LICENSE
└── README.md
```

---

## Requisitos Generales

### Base del sistema
- **Sistema operativo:** Windows 10 u 11 (64 bits).
- **PowerShell:** PowerShell 5.1 o PowerShell 7+.
- **Python:** [Python 3.11+](https://www.python.org/downloads/windows/).
- **Gestor de paquetes Python (`uv`):** [Astral uv](https://docs.astral.sh/uv/getting-started/installation/) *(se instala automáticamente si falta al ejecutar `scripts\install_all.ps1`)*.
- **Git** *(opcional si descargas el ZIP)*: [Git for Windows](https://git-scm.com/download/win).
- **Clientes MCP compatibles:** Antigravity (`mcp_config.json`) y OpenCode (`opencode.jsonc`).

### Aplicaciones de escritorio (según los servidores que actives)
- **AutoCAD MCP:** AutoCAD de escritorio (Civil 3D, Mechanical o Architecture) con soporte COM/ActiveX.
- **GNU Radio MCP:** GNU Radio 3.10+ vía [`radioconda`](https://github.com/ryanvolz/radioconda/releases) (ruta por defecto `%USERPROFILE%\radioconda`).
- **Visual Studio MCP:** [Visual Studio Community 2026](https://visualstudio.microsoft.com/) (o 2022+) y [.NET SDK 10](https://dotnet.microsoft.com/download) (o .NET 8+).
- **CapCut MCP:** [CapCut Desktop para Windows](https://www.capcut.com/) (FFmpeg se incluye automáticamente mediante `imageio-ffmpeg`).

---

## Descarga

Elige el método que prefieras para obtener la suite en tu equipo:

### Opción 1: Clonar con Git (Recomendado)

```powershell
git clone https://github.com/miguelproxx24/mcp-suite-miguel-romero.git C:\dev\mcp-suite-miguel-romero
Set-Location C:\dev\mcp-suite-miguel-romero
```

### Opción 2: Descargar archivo ZIP desde GitHub

1. Descarga el paquete desde:
   `https://github.com/miguelproxx24/mcp-suite-miguel-romero/archive/refs/heads/main.zip`
2. O descárgalo y descomprímelo directamente con PowerShell:

```powershell
New-Item -ItemType Directory -Path C:\dev -Force | Out-Null
Invoke-WebRequest -Uri "https://github.com/miguelproxx24/mcp-suite-miguel-romero/archive/refs/heads/main.zip" -OutFile "$env:TEMP\mcp-suite.zip"
Expand-Archive -Path "$env:TEMP\mcp-suite.zip" -DestinationPath C:\dev -Force
Rename-Item -Path C:\dev\mcp-suite-miguel-romero-main -NewName mcp-suite-miguel-romero
Set-Location C:\dev\mcp-suite-miguel-romero
```

### Opción 3: Descargar únicamente un servidor específico (Sparse Checkout)

Si solo necesitas uno de los servidores (por ejemplo `autocad-mcp`):

```powershell
git clone --filter=blob:none --sparse https://github.com/miguelproxx24/mcp-suite-miguel-romero.git C:\dev\mcp-suite-miguel-romero
Set-Location C:\dev\mcp-suite-miguel-romero
git sparse-checkout set autocad-mcp
```

---

## Instalación Rápida (Toda la Suite)

Desde la carpeta raíz `C:\dev\mcp-suite-miguel-romero`:

1. **Instalar dependencias y configurar autoinicio en Windows (`Startup`):**
   Crea el entorno `.venv` con `uv sync` en cada servidor, genera los accesos directos `.lnk` en `%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup` y crea el acceso directo `GNU Radio Live (MCP).lnk` en el Escritorio (si `radioconda` está presente):
   ```powershell
   powershell -ExecutionPolicy Bypass -File .\scripts\install_all.ps1
   ```

2. **Registrar los 4 servidores en Antigravity y OpenCode:**
   ```powershell
   powershell -ExecutionPolicy Bypass -File .\scripts\register_clients.ps1
   ```

3. **Iniciar los 4 demonios en segundo plano y verificar su estado:**
   ```powershell
   powershell -ExecutionPolicy Bypass -File .\scripts\start_all.ps1
   ```

4. **Comprobar salud en cualquier momento:**
   ```powershell
   powershell -ExecutionPolicy Bypass -File .\scripts\health_check.ps1
   ```
   Salida esperada cuando todos los servicios están activos:
   - `[ONLINE]  AutoCAD MCP -> http://127.0.0.1:8765/health`
   - `[ONLINE]  GNU Radio MCP -> http://127.0.0.1:8766/health`
   - `[ONLINE]  Visual Studio MCP -> http://127.0.0.1:8767/health`
   - `[ONLINE]  CapCut MCP -> http://127.0.0.1:8768/health`
   - `[ONLINE]  GNU Radio Live Bridge -> http://127.0.0.1:8769/status` *(solo cuando GNU Radio Live está abierto)*

> Si prefieres instalar **un solo servidor** de forma independiente, sigue las instrucciones dedicadas en su README:
> - [AutoCAD MCP — Descarga e Instalación](./autocad-mcp/README.md)
> - [GNU Radio MCP + Live — Descarga e Instalación](./gnuradio-mcp/README.md)
> - [Visual Studio MCP — Descarga e Instalación](./visualstudio-mcp/README.md)
> - [CapCut Desktop MCP — Descarga e Instalación](./capcut-mcp/README.md)

---

## Integración Manual con Clientes MCP

### Antigravity (`~/.gemini/.../mcp_config.json`)

```json
{
  "mcpServers": {
    "autocad": { "serverUrl": "http://127.0.0.1:8765/mcp" },
    "gnuradio": { "serverUrl": "http://127.0.0.1:8766/mcp" },
    "visualstudio": { "serverUrl": "http://127.0.0.1:8767/mcp" },
    "capcut": { "serverUrl": "http://127.0.0.1:8768/mcp" }
  }
}
```

### OpenCode (`~/.config/opencode/opencode.jsonc`)

```json
{
  "mcp": {
    "servers": {
      "autocad": { "type": "remote", "url": "http://127.0.0.1:8765/mcp", "disabled": false },
      "gnuradio": { "type": "remote", "url": "http://127.0.0.1:8766/mcp", "disabled": false },
      "visualstudio": { "type": "remote", "url": "http://127.0.0.1:8767/mcp", "disabled": false },
      "capcut": { "type": "remote", "url": "http://127.0.0.1:8768/mcp", "disabled": false }
    }
  }
}
```

---

## Mantenimiento y Actualización

- **Actualizar el repositorio y dependencias:**
  ```powershell
  Set-Location C:\dev\mcp-suite-miguel-romero
  git pull origin main
  powershell -ExecutionPolicy Bypass -File .\scripts\install_all.ps1
  powershell -ExecutionPolicy Bypass -File .\scripts\start_all.ps1
  ```
- **Revisar logs:** cada servidor guarda su bitácora y la del supervisor (`daemon.py`) en `<servidor>\logs\`.
- **Detener todos los demonios en segundo plano:**
  ```powershell
  foreach ($port in 8765, 8766, 8767, 8768) {
      Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue |
          ForEach-Object { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue }
  }
  ```

---

## Autor

**Miguel Romero** *(Miguel Ángel Romero Córdova)*  
Networking & Telecomunicaciones · Automatización e Infraestructura  
Sitio web: [https://www.miguelromero.site/](https://www.miguelromero.site/)

## Licencia

Distribuido bajo la licencia **MIT**. Consulta el archivo [`LICENSE`](./LICENSE) para más información.
