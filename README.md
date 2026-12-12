# Panoptes Local

A standalone, Windows 11-native local deployment of **Panoptes** — a Legal Metrology (Packaged Commodities Rules, 2011) packaged-commodity label inspection and compliance screening workspace.

> **Disclaimer:** Panoptes is an automated OCR and deterministic rule-screening decision-support tool. It is **not** an official government certification system or legal opinion.

## Architecture

- **Frontend:** Next.js App Router + React + TypeScript + Tailwind CSS + shadcn/ui (`web/`, port `3000`)
- **Backend API & OCR:** Python 3.12 + FastAPI + EasyOCR (CPU inference) + OpenCV + ReportLab PDF generator (`backend/`, port `8000`)
- **Database:** PostgreSQL 16 via Docker Compose (`docker-compose.local.yml`, local-only `127.0.0.1:5433`, database `panoptes_local`, persistent named volume `panoptes_local_pgdata`)
- **Local Storage:** Models, uploaded images, generated PDF dossiers, and logs stored under `backend/data/`

## Prerequisites (Windows 11)

- **Windows 11 (64-bit)** with PowerShell 5.1+ or PowerShell 7+
- **Python 3.12** (`python --version`)
- **Node.js 20+** and **npm** (`node --version`, `npm --version`)
- **Docker Desktop for Windows** (with WSL 2 / Linux containers running)
- **Git for Windows**

## Quick Start

1. Open **Docker Desktop** and wait until the engine status shows **Running**.
2. Open PowerShell in the `panoptes-local` directory and run the one-time setup script:

   ```powershell
   .\scripts\setup-local.ps1
   ```

   This script checks prerequisites, creates `.env.local` with independent random secrets, installs Python and Node.js dependencies, starts PostgreSQL, runs Alembic migrations, seeds PCR 2011 rules and local demo accounts, and verifies EasyOCR CPU model weights in `backend/data/models/`.

3. Start the full application stack:

   ```powershell
   .\scripts\start-local.ps1
   ```

4. Open in your browser:
   - **Frontend App:** http://localhost:3000
   - **FastAPI Docs:** http://localhost:8000/docs
   - **Health Endpoint:** http://localhost:8000/api/health

5. Stop all services safely (preserving database volume and uploaded files):

   ```powershell
   .\scripts\stop-local.ps1
   ```

6. Create a timestamped PostgreSQL backup in `backups/`:

   ```powershell
   .\scripts\backup-local.ps1
   ```

## Local Demo Accounts

When `PANOPTES_SEED_DEMO_ACCOUNTS=true` (configured in `.env.local`), setup seeds two synthetic local accounts:

| Role | Username | Default Local Password | Capabilities |
| :--- | :--- | :--- | :--- |
| `CITIZEN` | `demo.citizen` | `PanoptesDemo#2026` | Scan labels, view own history, download own PDF reports |
| `INSPECTOR` | `demo.inspector` | `PanoptesInsp#2026` | Full inspection history access, delete/clear inspection records |

Public registration on `/login` creates `CITIZEN` accounts only; `INSPECTOR` accounts are provisioned server-side.

## Directory Structure

```text
panoptes-local/
├── .env.local.example        # Safe environment template
├── .gitignore                # Excludes secrets, .venv, node_modules, backend/data, backups
├── docker-compose.local.yml  # Local-only PostgreSQL 16 + persistent volume + healthcheck
├── README.md                 # Project overview and quick start
├── LOCAL_DEPLOYMENT.md       # Detailed beginner operations & troubleshooting guide
├── backend/
│   ├── alembic/              # Database schema migrations
│   ├── app/                  # FastAPI routers, SQLAlchemy models, OCR & compliance services
│   ├── data/                 # Gitignored runtime storage (models/, uploads/, reports/, tmp/)
│   ├── presets/              # Synthetic packaged-commodity test images
│   ├── main.py               # FastAPI entry point
│   └── requirements.txt      # Pinned CPU-compatible Python dependencies
├── web/
│   ├── src/                  # Next.js App Router pages and shadcn/ui components
│   ├── .env.example          # Frontend API URL template (http://localhost:8000)
│   └── package.json          # Frontend dependencies and scripts
└── scripts/
    ├── setup-local.ps1       # Automated local environment bootstrap
    ├── start-local.ps1       # Start Postgres, FastAPI, and Next.js
    ├── stop-local.ps1        # Stop app & container without deleting DB data
    └── backup-local.ps1      # Timestamped pg_dump backup to backups/
```

## Detailed Guide

See [LOCAL_DEPLOYMENT.md](./LOCAL_DEPLOYMENT.md) for step-by-step instructions, manual commands, backup restoration, testing, and troubleshooting.
