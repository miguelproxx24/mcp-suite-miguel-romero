$endpoints = @(
    @{ Name = "AutoCAD MCP"; Url = "http://127.0.0.1:8765/health" },
    @{ Name = "GNU Radio MCP"; Url = "http://127.0.0.1:8766/health" },
    @{ Name = "Visual Studio MCP"; Url = "http://127.0.0.1:8767/health" },
    @{ Name = "CapCut MCP"; Url = "http://127.0.0.1:8768/health" },
    @{ Name = "GNU Radio Live Bridge"; Url = "http://127.0.0.1:8769/status" }
)

foreach ($ep in $endpoints) {
    try {
        $res = Invoke-RestMethod -Uri $ep.Url -TimeoutSec 3
        Write-Host "[ONLINE]  $($ep.Name) -> $($ep.Url)" -ForegroundColor Green
    } catch {
        Write-Host "[OFFLINE] $($ep.Name) -> $($ep.Url)" -ForegroundColor Yellow
    }
}
