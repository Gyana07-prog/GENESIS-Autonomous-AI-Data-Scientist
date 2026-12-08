$ErrorActionPreference = "Stop"
$RootDir = Split-Path -Parent $PSScriptRoot
Set-Location (Join-Path $RootDir "backend")

Write-Host "Starting GENESIS Backend on http://127.0.0.1:8000 ..." -ForegroundColor Cyan
Write-Host "Swagger Docs: http://127.0.0.1:8000/docs" -ForegroundColor DarkCyan

& (Join-Path $RootDir "backend\.venv\Scripts\uvicorn.exe") app.main:app --host 127.0.0.1 --port 8000 --reload
