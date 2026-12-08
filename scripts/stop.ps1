$RootDir = Split-Path -Parent $PSScriptRoot

foreach ($pidFile in @("storage\logs\backend.pid", "storage\logs\frontend.pid")) {
    $fullPath = Join-Path $RootDir $pidFile
    if (Test-Path $fullPath) {
        $procId = Get-Content $fullPath | Select-Object -First 1
        if ($procId -match '^\d+$') {
            Stop-Process -Id ([int]$procId) -Force -ErrorAction SilentlyContinue
            Write-Host "Stopped process $procId ($pidFile)"
        }
        Remove-Item $fullPath -Force -ErrorAction SilentlyContinue
    }
}
Write-Host "GENESIS stopped." -ForegroundColor Green
