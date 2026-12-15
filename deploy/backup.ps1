# Gene - Dec 12, 2026: Hot online SQLite WAL backup + media ZIP utility
param(
    [string]$OutputDir = "",
    # Gene - Dec 15, 2026: Automatically prune backup archives older than RetentionDays
    [int]$RetentionDays = 14
)

$ErrorActionPreference = "Stop"
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$VenvPy = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path $VenvPy)) { $VenvPy = "python" }
if (-not $OutputDir) { $OutputDir = Join-Path $Root "backups" }

New-Item -ItemType Directory -Force -Path $OutputDir | Out-Null
$Ts = Get-Date -Format "yyyyMMdd-HHmmss"
$ZipPath = Join-Path $OutputDir "myflo-help-backup-$Ts.zip"

$PyScript = @"
import os, sqlite3, tempfile, zipfile
from pathlib import Path

root = Path(r'$Root')
data_dir = root / 'data'
db_path = data_dir / 'myflo_help.db'
media_dir = data_dir / 'media'
zip_path = Path(r'$ZipPath')

if not db_path.exists():
    raise FileNotFoundError(f'Database not found: {db_path}')

with tempfile.TemporaryDirectory() as td:
    bak_db = Path(td) / 'myflo_help.db'
    src = sqlite3.connect(str(db_path), timeout=15.0)
    dst = sqlite3.connect(str(bak_db))
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()

    with zipfile.ZipFile(zip_path, 'w', compression=zipfile.ZIP_DEFLATED) as zf:
        zf.write(bak_db, 'data/myflo_help.db')
        if media_dir.exists():
            for p in media_dir.rglob('*'):
                if p.is_file():
                    zf.write(p, 'data/media/' + p.relative_to(media_dir).as_posix())
        env_file = root / '.env'
        if env_file.exists():
            zf.write(env_file, '.env')
print('Backup created:', zip_path)
"@

& $VenvPy -c $PyScript

if ($RetentionDays -gt 0) {
    $Cutoff = (Get-Date).AddDays(-$RetentionDays)
    Get-ChildItem -Path $OutputDir -Filter "myflo-help-backup-*.zip" -File |
        Where-Object { $_.LastWriteTime -lt $Cutoff } |
        ForEach-Object {
            Remove-Item $_.FullName -Force
            Write-Host "Pruned old backup: $($_.Name)"
        }
}
