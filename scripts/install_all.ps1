param(
    [string]$BaseDir = (Split-Path -Parent $PSScriptRoot)
)

$ErrorActionPreference = "Stop"

if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
    $env:Path = "$env:USERPROFILE\.local\bin;$env:USERPROFILE\.cargo\bin;$env:Path"
}

$servers = @(
    @{ Name = "autocad-mcp"; Shortcut = "AutoCAD-Local-MCP.lnk" },
    @{ Name = "gnuradio-mcp"; Shortcut = "GNURadio-Local-MCP.lnk" },
    @{ Name = "visualstudio-mcp"; Shortcut = "VisualStudio-Local-MCP.lnk" },
    @{ Name = "capcut-mcp"; Shortcut = "CapCut-Local-MCP.lnk" }
)

$startupDir = [Environment]::GetFolderPath("Startup")
$wsh = New-Object -ComObject WScript.Shell

foreach ($srv in $servers) {
    $dir = Join-Path $BaseDir $srv.Name
    if (-not (Test-Path $dir)) {
        continue
    }
    Push-Location $dir
    uv sync
    $pyw = Join-Path $dir ".venv\Scripts\pythonw.exe"
    if (-not (Test-Path $pyw)) {
        $pyw = Join-Path $dir ".venv\Scripts\python.exe"
    }
    $lnk = $wsh.CreateShortcut((Join-Path $startupDir $srv.Shortcut))
    $lnk.TargetPath = $pyw
    $lnk.Arguments = "`"$(Join-Path $dir 'daemon.py')`""
    $lnk.WorkingDirectory = $dir
    $lnk.Save()
    Pop-Location
    Write-Host "[OK] Instalado y registrado en Startup: $($srv.Name)" -ForegroundColor Green
}

$grcDir = Join-Path $BaseDir "gnuradio-mcp"
$rcPyw = Join-Path $env:USERPROFILE "radioconda\pythonw.exe"
if ((Test-Path $grcDir) -and (Test-Path $rcPyw)) {
    $desktop = [Environment]::GetFolderPath("Desktop")
    $grcLnk = $wsh.CreateShortcut((Join-Path $desktop "GNU Radio Live (MCP).lnk"))
    $grcLnk.TargetPath = $rcPyw
    $grcLnk.Arguments = "`"$(Join-Path $grcDir 'live_grc.py')`""
    $grcLnk.WorkingDirectory = $grcDir
    $grcLnk.Save()
    Write-Host "[OK] Acceso directo creado en Escritorio: GNU Radio Live (MCP)" -ForegroundColor Green
}
