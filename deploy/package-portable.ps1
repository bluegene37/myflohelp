# Gene - Dec 12, 2026: Package a self-contained portable ZIP ready to copy & run on any Windows server (no Node required)
param(
    [switch]$IncludeData
)

$ErrorActionPreference = "Stop"
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$OutDir = Join-Path $Root "dist-portable"
$StageDir = Join-Path $OutDir "MyFloHelp"
$ZipOut = Join-Path $OutDir "MyFloHelp-Portable.zip"

# Ensure frontend is freshly built
$NpmCmd = Get-Command npm -ErrorAction SilentlyContinue
if ($NpmCmd) {
    Write-Host "Building frontend/dist..."
    Push-Location (Join-Path $Root "frontend")
    try {
        & npm run build
        if ($LASTEXITCODE -ne 0) {
            throw "Frontend build failed with exit code $LASTEXITCODE."
        }
    } finally {
        Pop-Location
    }
}

if (Test-Path $StageDir) { Remove-Item -Recurse -Force $StageDir }
if (Test-Path $ZipOut) { Remove-Item -Force $ZipOut }
New-Item -ItemType Directory -Force -Path $StageDir | Out-Null

# Copy portable runtime files (excluding .venv, node_modules, __pycache__, .git)
Copy-Item (Join-Path $Root "install.bat") $StageDir
Copy-Item (Join-Path $Root "start.bat") $StageDir
Copy-Item (Join-Path $Root "backup.bat") $StageDir
Copy-Item (Join-Path $Root ".env.example") $StageDir
Copy-Item (Join-Path $Root "README.md") $StageDir
# Gene - Dec 26, 2026: Include version.json in portable bundles so release metadata stays accurate
$VersionJson = Join-Path $Root "version.json"
if (Test-Path $VersionJson) {
    Copy-Item $VersionJson $StageDir
}
Copy-Item -Recurse (Join-Path $Root "deploy") (Join-Path $StageDir "deploy")

$StageBackend = Join-Path $StageDir "backend"
New-Item -ItemType Directory -Force -Path $StageBackend | Out-Null
Copy-Item (Join-Path $Root "backend\requirements.txt") $StageBackend
Copy-Item -Recurse (Join-Path $Root "backend\app") (Join-Path $StageBackend "app")
Copy-Item -Recurse (Join-Path $Root "backend\assets") (Join-Path $StageBackend "assets")
if (Test-Path (Join-Path $Root "backend\scripts")) {
    Copy-Item -Recurse (Join-Path $Root "backend\scripts") (Join-Path $StageBackend "scripts")
}

# Remove __pycache__ inside stage
Get-ChildItem -Path $StageBackend -Recurse -Directory -Filter "__pycache__" | Remove-Item -Recurse -Force

# Copy pre-built frontend/dist so destination server needs zero Node.js
$StageDist = Join-Path $StageDir "frontend\dist"
New-Item -ItemType Directory -Force -Path (Split-Path $StageDist) | Out-Null
Copy-Item -Recurse (Join-Path $Root "frontend\dist") $StageDist

# Gene - Dec, 19, 2026: include compiled Windows scanner exe when present
$ScannerExe = Join-Path $Root "tools\unipaas-scanner\target\release\unipaas-scanner.exe"
if (Test-Path $ScannerExe) {
    $StageScannerDir = Join-Path $StageDir "tools\unipaas-scanner\target\release"
    New-Item -ItemType Directory -Force -Path $StageScannerDir | Out-Null
    Copy-Item $ScannerExe (Join-Path $StageScannerDir "unipaas-scanner.exe") -Force
}

if ($IncludeData -and (Test-Path (Join-Path $Root "data"))) {
    Write-Host "Including SQLite DB & media folder in portable bundle..."
    $StageData = Join-Path $StageDir "data"
    New-Item -ItemType Directory -Force -Path $StageData | Out-Null
    $SrcMedia = Join-Path $Root "data\media"
    if (Test-Path $SrcMedia) {
        Copy-Item -Recurse $SrcMedia (Join-Path $StageData "media")
    }
    # Gene - Dec 26, 2026: Snapshot SQLite WAL database with sqlite3 online backup() instead of raw file copy
    $SrcDb = Join-Path $Root "data\myflo_help.db"
    if (Test-Path $SrcDb) {
        $DstDb = Join-Path $StageData "myflo_help.db"
        $VenvPy = Join-Path $Root ".venv\Scripts\python.exe"
        $PyExe = if (Test-Path $VenvPy) { $VenvPy } else { "python" }
        $pyScript = "import sqlite3, sys; src=sqlite3.connect(sys.argv[1]); dst=sqlite3.connect(sys.argv[2]); src.backup(dst); dst.close(); src.close()"
        & $PyExe -c $pyScript $SrcDb $DstDb
        if ($LASTEXITCODE -ne 0) {
            throw "SQLite online backup failed while packaging portable bundle (exit code $LASTEXITCODE)."
        }
    }
}

Compress-Archive -Path $StageDir -DestinationPath $ZipOut -CompressionLevel Optimal
Write-Host "Portable bundle created: $ZipOut" -ForegroundColor Green
