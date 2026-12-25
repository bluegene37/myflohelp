# Gene - Dec 12, 2026: Portable one-click Windows installer for myFLO Help Center
param(
    [int]$Port = 8088,
    [string]$AdminEmail = "",
    # Gene - Dec, 25, 2026: support production env defaults on fresh installs instead of leaving development mode
    [switch]$Production,
    [string]$PublicBaseUrl = "",
    [string]$AllowedOrigins = "",
    [switch]$StartNow,
    [switch]$InstallService,
    [switch]$SkipFrontendBuild
)

$ErrorActionPreference = "Stop"
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Write-Host "=== myFLO Help Center One-Click Installer ===" -ForegroundColor Green
Write-Host "Install Root: $Root"

# 1. Verify Python 3.10+
$PyCmd = Get-Command python -ErrorAction SilentlyContinue
if (-not $PyCmd) {
    throw "Python 3.10+ was not found in PATH. Install Python 3.12+ and re-run install.bat."
}
$PyVer = & python -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"
Write-Host "Detected Python $PyVer"

# 2. Create portable .venv
$VenvDir = Join-Path $Root ".venv"
$VenvPy = Join-Path $VenvDir "Scripts\python.exe"
$VenvPip = Join-Path $VenvDir "Scripts\pip.exe"
if (-not (Test-Path $VenvPy)) {
    Write-Host "Creating Python virtual environment..."
    & python -m venv $VenvDir
}

# 3. Install backend dependencies (auto-use offline wheels folder if bundled)
$ReqFile = Join-Path $Root "backend\requirements.txt"
$WheelsDir = Join-Path $Root "deploy\wheels"
if (Test-Path $WheelsDir) {
    Write-Host "Installing dependencies from offline wheel cache..."
    & $VenvPip install --no-index --find-links $WheelsDir -r $ReqFile
} else {
    Write-Host "Installing Python dependencies..."
    & $VenvPip install -r $ReqFile
}

# 4. Generate portable .env with random JWT secret if missing
$EnvFile = Join-Path $Root ".env"
$EnvExample = Join-Path $Root ".env.example"
if (-not (Test-Path $EnvFile)) {
    Write-Host "Creating .env with cryptographically random JWT secret and admin password..."
    $Rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    $Bytes = New-Object byte[] 32
    $Rng.GetBytes($Bytes)
    $JwtSecret = [BitConverter]::ToString($Bytes).Replace("-", "").ToLower()
    $PassBytes = New-Object byte[] 16
    $Rng.GetBytes($PassBytes)
    # Gene - Dec 14, 2026: Generate random first-install admin password instead of a hardcoded literal
    $AdminPass = [Convert]::ToBase64String($PassBytes).Replace("+", "-").Replace("/", "_").TrimEnd("=")
    $Content = (Get-Content $EnvExample -Raw) `
        -replace "MYFLO_JWT_SECRET=.*", "MYFLO_JWT_SECRET=$JwtSecret" `
        -replace "MYFLO_DEFAULT_ADMIN_PASSWORD=.*", "MYFLO_DEFAULT_ADMIN_PASSWORD=$AdminPass" `
        -replace "MYFLO_HELP_PORT=.*", "MYFLO_HELP_PORT=$Port"
    if ($AdminEmail.Trim()) {
        $Content = $Content -replace "MYFLO_DEFAULT_ADMIN_EMAIL=.*", "MYFLO_DEFAULT_ADMIN_EMAIL=$($AdminEmail.Trim().ToLower())"
    }
    # Gene - Dec, 25, 2026: apply production env flags, staging banner off, public URL, and CORS origin when provided
    if ($Production) {
        $Content = $Content -replace "MYFLO_APP_ENV=.*", "MYFLO_APP_ENV=production"
        $Content = $Content -replace "MYFLO_STAGING_BANNER=.*", "MYFLO_STAGING_BANNER=false"
    }
    if ($PublicBaseUrl.Trim()) {
        $cleanUrl = $PublicBaseUrl.Trim().TrimEnd("/")
        $Content = $Content -replace "MYFLO_PUBLIC_BASE_URL=.*", "MYFLO_PUBLIC_BASE_URL=$cleanUrl"
        if (-not $AllowedOrigins.Trim()) {
            $AllowedOrigins = $cleanUrl
        }
    }
    if ($AllowedOrigins.Trim()) {
        $Content = $Content -replace "MYFLO_ALLOWED_ORIGINS=.*", "MYFLO_ALLOWED_ORIGINS=$($AllowedOrigins.Trim())"
    }
    Set-Content -Path $EnvFile -Value $Content -Encoding UTF8
    $FirstInstall = $true
} else {
    $FirstInstall = $false
}

# 5. Build frontend if dist/ is missing and Node.js is present (copied portable bundles already include dist/)
$DistIndex = Join-Path $Root "frontend\dist\index.html"
if (-not $SkipFrontendBuild -and -not (Test-Path $DistIndex)) {
    $NpmCmd = Get-Command npm -ErrorAction SilentlyContinue
    if ($NpmCmd) {
        Write-Host "Building Vue 3 frontend..."
        Push-Location (Join-Path $Root "frontend")
        try {
            & npm install
            & npm run build
        } finally {
            Pop-Location
        }
    } else {
        Write-Warning "frontend/dist/index.html missing and Node.js not installed. Copy pre-built frontend/dist/ or install Node 16+."
    }
}

# 6. Initialize SQLite WAL + FTS5 database and seed defaults idempotently
Write-Host "Initializing SQLite WAL + FTS5 database..."
Push-Location (Join-Path $Root "backend")
try {
    & $VenvPy -m app.init_db
} finally {
    Pop-Location
}

# 7. Optional Windows Service / Auto-Start registration
if ($InstallService) {
    & (Join-Path $PSScriptRoot "install-service.ps1") -Port $Port
}

Write-Host ""
Write-Host "=== Installation Complete ===" -ForegroundColor Green
Write-Host "URL: http://localhost:$Port"
if ($FirstInstall) {
    # if ($AdminEmail.Trim()) {
    #     Write-Host "Initial Admin Login: $($AdminEmail.Trim().ToLower()) / $AdminPass (change after signing in)" -ForegroundColor Yellow
    # } else {
    #     Write-Host "Generated random admin password in .env ($AdminPass). Set MYFLO_DEFAULT_ADMIN_EMAIL in .env and re-run init_db to seed your first admin user." -ForegroundColor Yellow
    # }
    # Gene - Dec, 25, 2026: do not echo generated admin password to terminal/install logs
    if ($AdminEmail.Trim()) {
        Write-Host "Initial admin account seeded for $($AdminEmail.Trim().ToLower()). Read MYFLO_DEFAULT_ADMIN_PASSWORD from .env, sign in, rotate the password, and remove it from .env." -ForegroundColor Yellow
    } else {
        Write-Host "Generated random MYFLO_DEFAULT_ADMIN_PASSWORD inside .env. Set MYFLO_DEFAULT_ADMIN_EMAIL in .env and re-run init_db to seed your first admin user." -ForegroundColor Yellow
    }
}
Write-Host "Run start.bat to launch myFLO Help Center."

if ($StartNow) {
    Start-Process -FilePath (Join-Path $Root "start.bat")
}
