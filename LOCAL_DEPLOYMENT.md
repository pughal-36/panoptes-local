# Panoptes Local Deployment Guide (Windows 11)

This guide explains how to install, run, back up, test, and troubleshoot **Panoptes Local** on Windows 11 using PowerShell, Docker Desktop, Python 3.12, and Node.js.

---

## 1. Before You Begin

Ensure the following tools are installed on your Windows 11 PC:

1. **Docker Desktop for Windows** (using the Linux containers / WSL 2 backend).
   - Start **Docker Desktop** from the Start Menu and wait until the bottom-left indicator shows **Engine running**.
2. **Python 3.12** (64-bit) — verify in PowerShell:
   ```powershell
   python --version
   ```
3. **Node.js (v20 or newer) and npm** — verify in PowerShell:
   ```powershell
   node --version
   npm --version
   ```
4. **Git for Windows** — verify in PowerShell:
   ```powershell
   git --version
   ```

---

## 2. First-Time Automated Setup

Open **PowerShell** (not WSL or Git Bash), navigate to your repository folder, and run:

```powershell
cd D:\Projects\panoptes-local
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\scripts\setup-local.ps1
```

What `setup-local.ps1` does automatically:
1. Verifies Python, Node.js, npm, and a running Docker Desktop engine.
2. Generates `.env.local` from `.env.local.example` with fresh random local secrets (`POSTGRES_PASSWORD` and `PANOPTES_AUTH_SECRET`) and creates `web/.env.local` (`NEXT_PUBLIC_API_URL=http://localhost:8000`).
3. Creates `backend/data/models`, `backend/data/uploads`, `backend/data/reports`, `backend/data/tmp`, and `backups/`.
4. Creates `backend/.venv` and installs all pinned dependencies from `backend/requirements.txt` (using PyTorch CPU wheels) and `backend/requirements-dev.txt`.
5. Installs Next.js packages in `web/` via `npm ci`.
6. Starts the `panoptes_local_postgres` container (`postgres:16-alpine`, bound only to `127.0.0.1:5433` to avoid conflicting with any system PostgreSQL on 5432) and waits until its healthcheck passes.
7. Runs `alembic upgrade head` against `panoptes_local` and seeds PCR 2011 rules, Rule 7 Table II thresholds, and synthetic demo accounts.
8. Pre-warms EasyOCR on CPU and verifies model weights in `backend/data/models/`.

> **Note on EasyOCR weights:** If `backend/data/models/craft_mlt_25k.pth` and `english_g2.pth` are not already present, EasyOCR automatically downloads them once (~98 MB total) into `backend/data/models/` during setup.

---

## 3. Starting and Stopping Panoptes

### Start All Services

```powershell
.\scripts\start-local.ps1
```

To run the production Next.js server (`npm run start`) instead of the dev server (`npm run dev`), first build `web` (`npm run build` inside `web/`) and then run:

```powershell
.\scripts\start-local.ps1 -ProdFrontend
```

Once started:
- **Web Workspace:** http://localhost:3000
- **API Health Check:** http://localhost:8000/api/health
- **Interactive API Docs:** http://localhost:8000/docs

### Stop All Services (Preserves Data)

```powershell
.\scripts\stop-local.ps1
```

This stops the Next.js server, stops the FastAPI Uvicorn server, and stops the PostgreSQL container **without** removing the `panoptes_local_pgdata` Docker volume or `backend/data/` files.

To keep PostgreSQL running while stopping only the web and API processes:

```powershell
.\scripts\stop-local.ps1 -KeepDatabase
```

---

## 4. Local Demo Accounts & Roles

The local environment seeds two synthetic test accounts (controlled by `PANOPTES_SEED_DEMO_ACCOUNTS=true` in `.env.local`):

- **Citizen Account:**
  - Username: `demo.citizen`
  - Password: `PanoptesDemo#2026`
  - Access: Upload/scan labels, view own inspections, download own uploaded images and PDF reports.
- **Inspector Account:**
  - Username: `demo.inspector`
  - Password: `PanoptesInsp#2026`
  - Access: View all inspections across users, delete individual inspections, clear history.

You can also register new Citizen accounts directly from **http://localhost:3000/login**.

---

## 5. Database Backups & Restore

### Create a Timestamped Backup

While PostgreSQL is running:

```powershell
.\scripts\backup-local.ps1
```

Backups are saved to `backups\panoptes_local_YYYYMMDD_HHmmss.sql` (gitignored).

### Restore from a Backup

```powershell
# Load credentials from .env.local, or substitute your POSTGRES_USER / POSTGRES_DB
Get-Content .\backups\panoptes_local_20261212_130000.sql | docker exec -i panoptes_local_postgres psql -U panoptes -d panoptes_local
```

---

## 6. Manual Commands (If Needed)

### Database & Migrations
```powershell
# Start PostgreSQL only
docker compose -f docker-compose.local.yml --env-file .env.local up -d postgres

# Check database health and tables
docker exec -it panoptes_local_postgres psql -U panoptes -d panoptes_local -c "\dt"

# Run Alembic migrations
cd D:\Projects\panoptes-local\backend
.\.venv\Scripts\python.exe -m alembic upgrade head
```

### Run Backend Manually
```powershell
cd D:\Projects\panoptes-local\backend
.\.venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000
```

### Run Frontend Manually
```powershell
cd D:\Projects\panoptes-local\web
npm run dev
```

### Run Tests & Quality Checks
```powershell
# Backend pytest suite
cd D:\Projects\panoptes-local\backend
.\.venv\Scripts\python.exe -m pytest -v

# Frontend lint, TypeScript check, and production build
cd D:\Projects\panoptes-local\web
npm run lint
npx tsc --noEmit
npm run build
```

---

## 7. Security & Isolation Notes

- PostgreSQL binds exclusively to `127.0.0.1:5433` and is **never** exposed on `0.0.0.0` or public networks.
- `.env.local`, `backend/.env`, `web/.env.local`, `backend/data/`, and `backups/` are excluded in `.gitignore`.
- Uploaded label images and generated forensic PDF reports require bearer token authentication and role/owner authorization.
- EasyOCR runs strictly on CPU (`gpu=False`), initialized once at FastAPI startup and reused across requests.

---

## 8. Troubleshooting

- **`docker info` fails / pipe not found:** Open **Docker Desktop** and wait until the Linux container engine finishes booting before running `setup-local.ps1` or `start-local.ps1`.
- **Port 5433 already in use:** Change `POSTGRES_PORT` in `.env.local` (e.g., `5434`) and update the port in `DATABASE_URL` inside `.env.local` to match.
- **Port 8000 or 3000 already in use:** Run `.\scripts\stop-local.ps1` or check `Get-NetTCPConnection -LocalPort 8000,3000`.
- **EasyOCR slow on first scan:** EasyOCR pre-warms at API startup (`~5-10s` on CPU). Subsequent scans reuse the initialized reader in memory.
- **PowerShell script execution policy error:** Run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` in your PowerShell terminal first.
