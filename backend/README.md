# AI Job Automation Platform — Monolith Backend

Monolith FastAPI backend for fetching global jobs across job platforms and direct company career portals (ATS), storing normalized postings in SQLite/SQL, and preparing the foundation for AI resume matching & automated applications.

## Supported Job Sources (Built-in Connectors)

**Job Platforms**
- `remotive` — Remotive global remote jobs
- `arbeitnow` — Arbeitnow international & European jobs (including visa-sponsored roles)
- `remoteok` — RemoteOK worldwide remote feed

**Direct Company Career Portals**
- `greenhouse` — Any company hosted on Greenhouse (`boards-api.greenhouse.io`), e.g. `stripe`, `cloudflare`, `gitlab`
- `lever` — Any company hosted on Lever (`api.lever.co`), e.g. `spotify`
- `ashby` — Any company hosted on Ashby (`api.ashbyhq.com`), e.g. `linear`

## Quick Start (Windows PowerShell)

```powershell
cd "C:\Users\Nucleus Technology\.gemini\antigravity\scratch\job-automation-platform\backend"
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Open interactive Swagger docs to test endpoints:
- Swagger UI: http://127.0.0.1:8000/docs
- Health Check: http://127.0.0.1:8000/api/v1/health

## Run Tests

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```
