# Installation & Local Execution Guide (Windows)

## Prerequisites
- **Python 3.10+** (verified on Python 3.10.11)
- **Node.js 20+ / npm** (for the React frontend; if not on global `PATH`, `scripts/start.ps1` also checks `%LOCALAPPDATA%\nodejs\node-v22.12.0-win-x64`)

## Quick Start
1. Run setup (creates `.env`, Python `.venv`, installs backend & frontend dependencies):
   ```powershell
   .\scripts\setup.ps1
   ```
2. Generate the 5 sample datasets in `sample_datasets/`:
   ```powershell
   .\backend\.venv\Scripts\python.exe .\scripts\seed_demo.py
   ```
3. Start backend (`http://127.0.0.1:8000`) and frontend (`http://localhost:5173`):
   ```powershell
   .\scripts\start.ps1
   ```
4. Stop all services:
   ```powershell
   .\scripts\stop.ps1
   ```

## Docker Deployment
```bash
docker compose up --build
```
- Backend API: `http://localhost:8000/docs`
- Frontend UI: `http://localhost:3000`
