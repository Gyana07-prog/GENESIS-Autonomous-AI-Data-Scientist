$ErrorActionPreference = "Stop"
$RootDir = Split-Path -Parent $PSScriptRoot
Set-Location $RootDir

$portableNode = Join-Path $env:LOCALAPPDATA "nodejs\node-v22.12.0-win-x64"
if (-not (Get-Command npm -ErrorAction SilentlyContinue) -and (Test-Path $portableNode)) {
    $env:Path = "$portableNode;$env:Path"
}

Write-Host "Starting GENESIS Backend on http://127.0.0.1:8000 ..." -ForegroundColor Cyan
$backendProc = Start-Process -FilePath "backend\.venv\Scripts\uvicorn.exe" `
    -ArgumentList "app.main:app", "--host", "127.0.0.1", "--port", "8000", "--reload" `
    -WorkingDirectory (Join-Path $RootDir "backend") `
    -PassThru

$backendProc.Id | Out-File -FilePath (Join-Path $RootDir "storage\logs\backend.pid") -Encoding ascii

if (Get-Command npm -ErrorAction SilentlyContinue) {
    if (Test-Path "frontend\package.json") {
        Write-Host "Starting GENESIS Frontend on http://localhost:5173 ..." -ForegroundColor Cyan
        $frontendProc = Start-Process -FilePath "npm.cmd" `
            -ArgumentList "run", "dev" `
            -WorkingDirectory (Join-Path $RootDir "frontend") `
            -PassThru
        $frontendProc.Id | Out-File -FilePath (Join-Path $RootDir "storage\logs\frontend.pid") -Encoding ascii
    }
}

Write-Host "GENESIS started. Use .\scripts\stop.ps1 to stop services." -ForegroundColor Green
