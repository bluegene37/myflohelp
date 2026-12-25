# Gene - Dec 12, 2026: Hot online SQLite WAL backup + media ZIP utility
param(
    [string]$OutputDir = "",
    # Gene - Dec 15, 2026: Automatically prune backup archives older than RetentionDays
    [int]$RetentionDays = 14,
    # Gene - Dec, 25, 2026: keep plaintext .env out of backup zips unless explicitly requested for local DR
    [switch]$IncludeEnv,
    # Gene - Dec 26, 2026: Optional install root override so deploy-web20.ps1 can run the staged backup script against InstallDir
    [string]$RootDir = ""
)

$ErrorActionPreference = "Stop"
if ($RootDir.Trim()) {
    $Root = (Resolve-Path $RootDir).Path
} else {
    $Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
}
$VenvPy = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path $VenvPy)) { $VenvPy = "python" }
if (-not $OutputDir) { $OutputDir = Join-Path $Root "backups" }

New-Item -ItemType Directory -Force -Path $OutputDir | Out-Null
$Ts = Get-Date -Format "yyyyMMdd-HHmmss"
$ZipPath = Join-Path $OutputDir "myflo-help-backup-$Ts.zip"

# $PyScript = @"
# import os, sqlite3, tempfile, zipfile
# from pathlib import Path
# ...
# "@
# & $VenvPy -c $PyScript
# Gene - Dec, 25, 2026: pass paths via env vars, honor MYFLO_HELP_DATA_DIR, scrub reset tokens, and fail before pruning
$PyScript = @'
import os, sqlite3, tempfile, zipfile
from pathlib import Path

root = Path(os.environ['MYFLO_BAK_ROOT']).resolve()
zip_path = Path(os.environ['MYFLO_BAK_ZIP']).resolve()
include_env = os.environ.get('MYFLO_BAK_INCLUDE_ENV', '0') == '1'

data_dir_raw = ''
env_file = root / '.env'
if env_file.is_file():
    for raw_line in env_file.read_text(encoding='utf-8', errors='replace').splitlines():
        line = raw_line.strip()
        if not line or line.startswith('#'):
            continue
        if line.startswith('MYFLO_HELP_DATA_DIR='):
            data_dir_raw = line.split('=', 1)[1].strip().strip('"').strip("'")
            break

data_dir = Path(data_dir_raw) if data_dir_raw else (root / 'data')
if not data_dir.is_absolute():
    data_dir = (root / data_dir).resolve()
db_path = data_dir / 'myflo_help.db'
media_dir = data_dir / 'media'

if not db_path.exists():
    raise FileNotFoundError(f'Database not found: {db_path}')

with tempfile.TemporaryDirectory() as td:
    bak_db = Path(td) / 'myflo_help.db'
    src = sqlite3.connect(str(db_path), timeout=15.0)
    dst = sqlite3.connect(str(bak_db))
    try:
        src.backup(dst)
        dst.execute("DELETE FROM password_reset_tokens")
        dst.commit()
        # Gene - Dec, 25, 2026: verify copied DB integrity before archiving or pruning old backups
        check_rows = [str(r[0]) for r in dst.execute("PRAGMA integrity_check").fetchall()]
        if check_rows != ["ok"]:
            raise RuntimeError(f"SQLite backup integrity_check failed: {'; '.join(check_rows)}")
    finally:
        dst.close()
        src.close()

    with zipfile.ZipFile(zip_path, 'w', compression=zipfile.ZIP_DEFLATED) as zf:
        zf.write(bak_db, 'data/myflo_help.db')
        if media_dir.exists():
            for p in media_dir.rglob('*'):
                if p.is_file():
                    zf.write(p, 'data/media/' + p.relative_to(media_dir).as_posix())
        if include_env and env_file.exists():
            zf.write(env_file, '.env')
print('Backup created:', zip_path)
'@

$env:MYFLO_BAK_ROOT = $Root
$env:MYFLO_BAK_ZIP = $ZipPath
$env:MYFLO_BAK_INCLUDE_ENV = if ($IncludeEnv) { "1" } else { "0" }
# Gene - Dec 26, 2026: Execute Python via a temp .py file instead of -c because Windows PowerShell 5.1 strips embedded double quotes in native args
$TempPy = Join-Path ([System.IO.Path]::GetTempPath()) ("myflo-backup-" + [Guid]::NewGuid().ToString("N") + ".py")
$pyExit = 1
try {
    $Utf8NoBom = New-Object System.Text.UTF8Encoding($false)
    [System.IO.File]::WriteAllText($TempPy, $PyScript, $Utf8NoBom)
    & $VenvPy $TempPy
    $pyExit = $LASTEXITCODE
} finally {
    Remove-Item -Path $TempPy -Force -ErrorAction SilentlyContinue
    Remove-Item Env:MYFLO_BAK_ROOT -ErrorAction SilentlyContinue
    Remove-Item Env:MYFLO_BAK_ZIP -ErrorAction SilentlyContinue
    Remove-Item Env:MYFLO_BAK_INCLUDE_ENV -ErrorAction SilentlyContinue
}
if ($pyExit -ne 0 -or (-not (Test-Path $ZipPath))) {
    throw "Backup creation failed (exit code $pyExit); skipping old backup pruning."
}

if ($RetentionDays -gt 0) {
    $Cutoff = (Get-Date).AddDays(-$RetentionDays)
    Get-ChildItem -Path $OutputDir -Filter "myflo-help-backup-*.zip" -File |
        Where-Object { $_.LastWriteTime -lt $Cutoff } |
        ForEach-Object {
            Remove-Item $_.FullName -Force
            Write-Host "Pruned old backup: $($_.Name)"
        }
}
