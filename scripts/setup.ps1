$ErrorActionPreference = "Stop"
Write-Host "=== GENESIS Setup ===" -ForegroundColor Cyan

$RootDir = Split-Path -Parent $PSScriptRoot
Set-Location $RootDir

$portableNode = Join-Path $env:LOCALAPPDATA "nodejs\node-v22.12.0-win-x64"
if (-not (Get-Command npm -ErrorAction SilentlyContinue) -and (Test-Path $portableNode)) {
    $env:Path = "$portableNode;$env:Path"
}

if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host "Created .env from .env.example"
}

if (-not (Test-Path "backend\.venv")) {
    Write-Host "Creating Python virtual environment..."
    python -m venv backend\.venv
}

Write-Host "Installing backend dependencies..."
& "backend\.venv\Scripts\python.exe" -m pip install --upgrade pip
& "backend\.venv\Scripts\pip.exe" install -r backend\requirements.txt

if (Get-Command npm -ErrorAction SilentlyContinue) {
    if (Test-Path "frontend\package.json") {
        Write-Host "Installing frontend dependencies..."
        Set-Location "frontend"
        npm install
        Set-Location $RootDir
    }
} else {
    Write-Warning "Node.js / npm not found in PATH. Install Node.js LTS to build/run the frontend."
}

Write-Host "Setup complete!" -ForegroundColor Green
