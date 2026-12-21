# CI/CD Setup & Operations Guide (`web20`)

Automated **Test → Build → Deploy** pipeline for **myFLO Help Center** using **GitHub Actions** and a **self-hosted Windows runner** on `web20`.

## Pipeline Architecture

```text
Push to main ──▶ Auto Release Version (bumps version.json & frontend/package.json)
                        │ (after Auto Release Version succeeds; PRs run CI directly)
                        ▼
GitHub-Hosted CI (ubuntu-latest)
  ├─ 1. Python 3.12 + pytest -v (backend test suite)
  ├─ 2. PowerShell AST syntax validation (deploy/*.ps1)
  ├─ 3. Node 20 + npm ci + npm run build (Vue 3 SPA with bumped version.json)
  └─ 4. Package portable release artifact (myflohelp-release-<sha>, incl. version.json)
        │
        ├─ Windows Runner (windows-latest): build-scanner-windows
        │   └─ cargo test --locked && cargo build --release --locked -> unipaas-scanner.exe
        │
        │ (after Auto Release Version on main or manual workflow_dispatch — NEVER on PRs)
        ▼
Self-Hosted CD Runner on web20 ([self-hosted, windows, web20])
  ├─ 1. Download verified CI release bundle + Windows scanner binary (unipaas-scanner.exe)
  ├─ 2. Create hot SQLite + media backup (deploy\backup.ps1 -> backups\)
  ├─ 3. Snapshot current code for rollback (_releases\rollback-<timestamp>)
  ├─ 4. Stop MyFloHelpCenter (auto-detects NSSM, Windows Service, or Scheduled Task)
  ├─ 5. Sync app code/dist only (preserves .env, data\, backups\, .venv\)
  ├─ 6. Update .venv packages if backend\requirements.txt SHA-256 changed
  ├─ 7. Run python -m app.init_db (idempotent schema check)
  ├─ 8. Start MyFloHelpCenter
  └─ 9. Verify http://127.0.0.1:<port>/api/health + SPA /
        └─ On failure: automatically restore rollback snapshot & restart service
```

Because CI builds `frontend/dist` on GitHub, **`web20` does not need Node.js or Git installed**.

---

## Part 1: Configure GitHub Repository Variables

In GitHub, open **Repository → Settings → Secrets and variables → Actions → Variables** and create:

| Variable Name | Required | Example / Default | Purpose |
| :--- | :--- | :--- | :--- |
| `WEB20_INSTALL_DIR` | **Yes** | `D:\Apps\MyFloHelp` | Exact installation folder of MyFloHelp on `web20` (must already contain `.env`) |
| `WEB20_SERVICE_NAME` | No | `MyFloHelpCenter` | Windows Service, NSSM service, or Scheduled Task name |
| `WEB20_PORT` | No | Auto-read from `.env` (`8088`) | Override port if not using `MYFLO_HELP_PORT` in `.env` |
| `WEB20_SITE_URL` | No | `https://help.myflo.com.au` | Production URL shown in GitHub Environment UI |
| `WEB20_HEALTH_URL` | No | `https://help.myflo.com.au/api/health` | Optional external IIS health check probe after local health passes |

---

## Part 2: One-Time Self-Hosted Runner Setup on `web20`

No inbound firewall ports need to be opened on `web20`; the runner connects outbound to GitHub over HTTPS.

1. In GitHub, go to **Repository → Settings → Actions → Runners → New self-hosted runner**.
2. Choose **Windows** and **x64**, and copy the **download URL** and **registration token** shown on that page.
3. On **`web20`**, open **PowerShell as Administrator** and run:

```powershell
New-Item -ItemType Directory -Force -Path "C:\actions-runner\myflohelp" | Out-Null
Set-Location "C:\actions-runner\myflohelp"

# Download & extract the runner zip shown in GitHub (replace <VERSION> with the latest shown)
Invoke-WebRequest -Uri "https://github.com/actions/runner/releases/download/v<VERSION>/actions-runner-win-x64-<VERSION>.zip" -OutFile "actions-runner.zip"
Expand-Archive -Path "actions-runner.zip" -DestinationPath "." -Force
Remove-Item "actions-runner.zip"

# Register runner with the required 'web20' label and install it as an auto-start Windows Service
.\config.cmd --url https://github.com/bluegene37/myflohelp --token <YOUR_RUNNER_TOKEN> --name web20-myflohelp --labels web20 --unattended --runasservice
```

> [!IMPORTANT]
> When prompted (or in `services.msc`), run the runner service as **`NT AUTHORITY\SYSTEM`** (default when `--unattended --runasservice` is passed as Administrator) or a local Administrator account that has permission to stop/start `MyFloHelpCenter` and write to `WEB20_INSTALL_DIR`.

4. Return to **GitHub → Settings → Actions → Runners** and confirm `web20-myflohelp` shows **Idle** with labels:
   `self-hosted`, `Windows`, `X64`, `web20`.

### Security Notes
- The `deploy-web20` job **never runs on `pull_request` events** — it triggers only on pushes to `main` or manual `workflow_dispatch`.
- Keep the repository private or enable branch protection on `main` (requiring pull requests / reviews before merge) so untrusted code cannot trigger production deployments.

---

## Part 3: Daily Usage, Manual Runs & Rollbacks

### Automatic Deployments
Push or merge to `main`:
```powershell
git push origin main
```
`Auto Release Version` runs first to bump `version.json` and `frontend/package.json` on `main`. Once it succeeds, `CI/CD — Test, Build & Deploy to web20` automatically runs tests, builds the updated bundle (with `version.json`), and deploys it to `web20`.

### Manual Deployments / CI-Only Checks
In GitHub, go to **Actions → CI/CD — Test, Build & Deploy to web20 → Run workflow**:
- **`skip_deploy`**: Run backend tests, script validation, and frontend build without touching `web20`.
- **`force_pip_install`**: Re-run `pip install -r backend\requirements.txt` on `web20` even if `requirements.txt` did not change.
- **`skip_backup`**: Skip pre-deploy SQLite/media backup (not recommended).

### Manual Rollback on `web20`
`deploy-web20.ps1` retains the last 3 code snapshots under `<WEB20_INSTALL_DIR>\_releases\rollback-*` and automatically rolls back if service startup or `/api/health` fails.

To manually roll back on `web20` (as Administrator):

```powershell
Set-Location D:\Apps\MyFloHelp   # replace with your WEB20_INSTALL_DIR

# List available rollback snapshots
powershell -ExecutionPolicy Bypass -File deploy\rollback-web20.ps1 -ListOnly

# Roll back to the most recent snapshot
powershell -ExecutionPolicy Bypass -File deploy\rollback-web20.ps1

# Or roll back to a specific snapshot
powershell -ExecutionPolicy Bypass -File deploy\rollback-web20.ps1 -SnapshotName rollback-20261216-153000
```

### Logs, Backups & Deployment Metadata on `web20`
- **Last deploy metadata:** `<WEB20_INSTALL_DIR>\data\logs\last-deploy.json`
- **Pre-deploy hot backups (14-day retention):** `<WEB20_INSTALL_DIR>\backups\myflo-help-backup-*.zip`
- **Code rollback snapshots (last 3 kept):** `<WEB20_INSTALL_DIR>\_releases\rollback-*`
- **Application logs:** `<WEB20_INSTALL_DIR>\data\logs\app.log`
