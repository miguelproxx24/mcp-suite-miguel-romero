param(
    [string]$BaseDir = (Split-Path -Parent $PSScriptRoot)
)

$servers = @(
    @{ Name = "autocad-mcp"; Port = 8765 },
    @{ Name = "gnuradio-mcp"; Port = 8766 },
    @{ Name = "visualstudio-mcp"; Port = 8767 },
    @{ Name = "capcut-mcp"; Port = 8768 }
)

foreach ($srv in $servers) {
    $dir = Join-Path $BaseDir $srv.Name
    if (-not (Test-Path $dir)) { continue }

    Get-NetTCPConnection -LocalPort $srv.Port -State Listen -ErrorAction SilentlyContinue | ForEach-Object {
        Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue
    }
    Get-CimInstance Win32_Process | Where-Object {
        $_.CommandLine -like "*$($srv.Name)*" -and $_.CommandLine -notlike "*live_grc.py*"
    } | ForEach-Object {
        Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue
    }

    $pyw = Join-Path $dir ".venv\Scripts\pythonw.exe"
    if (-not (Test-Path $pyw)) { $pyw = Join-Path $dir ".venv\Scripts\python.exe" }
    Start-Process -FilePath $pyw -ArgumentList "`"$(Join-Path $dir 'daemon.py')`"" -WorkingDirectory $dir
    Write-Host "[INICIADO] $($srv.Name) en puerto $($srv.Port)" -ForegroundColor Cyan
}

Start-Sleep -Seconds 5
& (Join-Path $PSScriptRoot "health_check.ps1")
