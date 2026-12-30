# myFLO Help Center

Standalone, **100% portable** User Manual, Help Screen, and Knowledge Base application built with **Vue 3**, **Python 3.12 FastAPI**, and **SQLite (WAL + FTS5)** around the **myFLO** brand identity.

## Key Features
- **Public Customer Help + Staff RBAC:** Customer User Guides & Release Notes are public; Staff Login (`admin`, `editor`, `developer`, `support`) unlocks Internal Support SOPs, Developer Docs, and the Authoring Studio.
- **Single & Bulk Document Converter:** Converts `.docx`, `.md`, `.pdf`, `.html`, and `.zip` archives into standardized Markdown with automatic visual-heading detection, SHA-256 screenshot deduplication, and `Figure N:` caption preservation.
- **2018–2026 Archive Triage Queue:** Groups version variants (`V1`, `_Orig`, `\Sent\`) into duplicate clusters with similarity scoring, year tags, and bulk Approve / Publish / Supersede / Archive actions.
- **Hybrid Visual & Markdown Editor:** TipTap WYSIWYG editor with screenshot paste/drag-and-drop upload, Markdown source toggle, full revision diffs, and one-click rollback.
- **Ultra-Fast `Ctrl+K` Search:** Two-tier search combining client-side `MiniSearch` (0ms fuzzy autocomplete) and SQLite FTS5 BM25 highlighted snippets.
- **Branded Exports:** Download any guide as branded **Word (`.docx`)** (using the official myFLO letterhead template) or **PDF**.
- **Future `Chips` Integration Hooks:** Built-in `/help?screen=...`, `/help?legacyDocId=...`, chromeless `/embed?screen=...` (with `postMessage` resize), and `GET /api/v1/context`.
- **Database Map & uniPaaS SQL Converter:** Scans uniPaaS XML (and optional SQL Server metadata) to map table connections (`locate`, `range`, `link_write_init`, SQL FKs), Where Used program usages, program call graphs, converted T-SQL with inline child tasks, and SQL Index Advisor `CREATE NONCLUSTERED INDEX` scripts.
- **API Reference, OpenAPI 3.1 & Live Try-It:** C# controller and cross-codebase Where Used catalog (`MyFloAPI`, `Chips`, `uniPaaS`, `Offline App`) with OpenAPI 3.1 export, contract drift audit, 6-language client request snippets, and an optional origin-locked Try-It test runner.
- **Live Broker Monitor & Federated `Ctrl+K` Search:** Real-time WebBrokerMonitorV2 dashboard with 14-day SQLite telemetry rollups, traffic anomaly detection, durable incident acknowledgments, webhook/email alert hooks, and unified `Ctrl+K` search across guides, APIs, SQL tables, uniPaaS programs, and the Dev Playbook.

---

## One-Click Install (Local or Any New Windows Server)

Because FastAPI serves `/api/*`, `/media/*`, and the built Vue SPA (`frontend/dist/`) on a single port, **destination servers only need Python 3.12+** (Node.js is not required when copying a packaged bundle).

1. **Double-click `install.bat`** (or run `powershell -ExecutionPolicy Bypass -File deploy\install.ps1 -AdminEmail you@yourdomain.com`).
   - Creates `.venv/`, installs Python dependencies, generates `.env` with a fresh random JWT secret and random initial admin password, and initializes `data/myflo_help.db` (SQLite WAL + FTS5).
2. **Double-click `start.bat`** to launch on `http://localhost:8088` (or your configured `MYFLO_HELP_PORT`).
3. **Sign in to Staff Studio:**
   - Configure `MYFLO_DEFAULT_ADMIN_EMAIL` and `MYFLO_DEFAULT_ADMIN_PASSWORD` in `.env` (or pass `-AdminEmail` to `deploy\install.ps1`), then initialize the DB before signing in.

---

## Moving / Copying to Another Server
1. Run `powershell -ExecutionPolicy Bypass -File deploy\package-portable.ps1 -IncludeData` to generate `dist-portable/MyFloHelp-Portable.zip` (includes pre-built `frontend/dist/` plus your SQLite DB and media assets).
2. Copy and unzip onto the target Windows server (e.g., `D:\Apps\MyFloHelp`).
3. Double-click `install.bat` (or `deploy\install.ps1 -InstallService` to register auto-start on boot).
4. **Hot Backup Anytime:** Double-click `backup.bat` (or use **Studio → Settings → Download Full Backup**).

---

## Windows Server IIS Reverse Proxy Setup (`help.myflo.com.au`)
1. Install **IIS URL Rewrite** and **Application Request Routing (ARR)** (enable Proxy in ARR Server Proxy Settings).
2. Run `deploy\install.ps1 -InstallService -Port 8088` so FastAPI runs automatically on `127.0.0.1:8088`.
3. Create an IIS site for `help.myflo.com.au` pointing to an empty site root and copy `deploy\web.config` into that site root.

---

## Future `Chips` Integration Reference (Zero `Chips` Changes Required Yet)
- **Full-Page Deep Link:** `https://help.myflo.com.au/help?screen=JOBSCHEDULER`
- **Legacy Doc ID Link:** `https://help.myflo.com.au/help?legacyDocId=46159`
- **Chromeless Modal/Iframe Embed:** `https://help.myflo.com.au/embed?screen=JOBSCHEDULER`
- **JSON Context API:** `GET /api/v1/context?screen=JOBSCHEDULER`

---

<!-- Gene - Dec, 22, 2026: Vercel staging removed; deployments target web20 only
## Vercel Staging / Testing Deployment

This repository includes `vercel.json`, `api/index.py`, and root `requirements.txt` so both the **Vue 3 Vite SPA** and **FastAPI backend** deploy together as a single Vercel project for testing and stakeholder previews.

1. **Import the repository in Vercel** with Root Directory set to `./` (Vercel reads `vercel.json` automatically to install/build `frontend/` and route `/api/*` and `/media/*` to `api/index.py`).
2. **Configure recommended Vercel Environment Variables:**
   - `MYFLO_JWT_SECRET` *(required: long random secret for signing staff auth cookies)*
   - `MYFLO_DEFAULT_ADMIN_EMAIL` *(required for Staff Studio: initial admin email address)*
   - `MYFLO_DEFAULT_ADMIN_PASSWORD` *(required for Staff Studio: initial admin password)*
   - `MYFLO_STAGING_BANNER` *(defaults to `true` on preview/staging; set `false` or `MYFLO_APP_ENV=production` to hide the top staging banner)*
   - `MYFLO_STAGING_BANNER_TEXT` *(optional custom message for the top staging banner)*
   - `MYFLO_SEED_DEMO_DATA` *(defaults to `true` on Vercel so preview deployments start with sample public, internal, and developer guides)*
3. **Serverless Testing Behavior & Limitations:**
   - **Staging Banner:** A dismissible top staging banner (`PREVIEW ENVIRONMENT` / `STAGING ENVIRONMENT`) displays across public and studio views (excluded on chromeless `/embed` routes and printouts).
   - **Ephemeral `/tmp` Storage:** On Vercel, SQLite and uploaded `/media/*` files reside in `/tmp/myflo-help-data` and reset between cold starts or redeploys. Use **Studio → Settings → Download Full Backup (.zip)** to export test data.
   - **Print / PDF & Uploads:** When headless Chrome/Edge is unavailable in serverless mode, the **PDF** button opens `/api/v1/articles/{slug}/export/print?autoprint=1` (branded print-to-PDF view). File/ZIP uploads are subject to Vercel's `4.5 MB` request body limit, and local workstation folder scanning is disabled.

---
-->

## CI/CD Automated Deployment (GitHub Actions → `web20`)

This repository includes an automated pipeline in [`.github/workflows/ci-cd-web20.yml`](.github/workflows/ci-cd-web20.yml):
1. **CI (`ubuntu-latest`)**: Runs backend `pytest`, validates PowerShell syntax across `deploy/*.ps1`, builds `frontend/dist/`, and uploads a portable release artifact.
2. **CD (`[self-hosted, windows, web20]`)**: On push to `main` (or manual `workflow_dispatch`), runs a hot backup (`deploy\backup.ps1`), creates a rollback snapshot, updates only app code/assets/`frontend/dist` (preserving `.env`, `data/`, `backups/`, and `.venv/`), runs `app.init_db`, restarts `MyFloHelpCenter`, verifies `/api/health`, and automatically rolls back on failure.

See [`deploy/CICD_SETUP.md`](deploy/CICD_SETUP.md) for one-time GitHub variable and `web20` runner registration steps, plus manual rollback usage (`deploy\rollback-web20.ps1`).
