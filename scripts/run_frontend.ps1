$ErrorActionPreference = "Stop"
$RootDir = Split-Path -Parent $PSScriptRoot

$portableNode = Join-Path $env:LOCALAPPDATA "nodejs\node-v22.12.0-win-x64"
if (-not (Get-Command npm -ErrorAction SilentlyContinue) -and (Test-Path $portableNode)) {
    $env:Path = "$portableNode;$env:Path"
}

if (-not (Get-Command npm -ErrorAction SilentlyContinue)) {
    Write-Error "Node.js / npm not found. Install Node.js LTS or run .\scripts\setup.ps1."
}

Set-Location (Join-Path $RootDir "frontend")
Write-Host "Starting GENESIS Frontend on http://localhost:5173 ..." -ForegroundColor Cyan
npm run dev
