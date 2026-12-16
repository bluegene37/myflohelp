# Gene - Dec 16, 2026: Manual rollback helper for web20 using snapshots in _releases\ (Windows PowerShell 5.1+ compatible)
param(
    [string]$InstallDir = "",
    [string]$SnapshotName = "",
    [string]$ServiceName = "MyFloHelpCenter",
    [int]$Port = 0,
    [switch]$ListOnly,
    [switch]$SkipHealthCheck,
    [switch]$AllowMissingService
)

$ErrorActionPreference = "Stop"

if ($InstallDir.Trim()) {
    if (-not (Test-Path $InstallDir)) {
        throw "InstallDir does not exist: $InstallDir"
    }
    $InstallResolved = (Resolve-Path $InstallDir).Path
} else {
    $InstallResolved = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
}

$ReleasesDir = Join-Path $InstallResolved "_releases"
if (-not (Test-Path $ReleasesDir)) {
    if ($ListOnly) {
        Write-Host "No _releases directory found at $ReleasesDir."
        exit 0
    }
    throw "No _releases directory found at $ReleasesDir."
}

$Snapshots = @(Get-ChildItem -Path $ReleasesDir -Directory -Filter "rollback-*" | Sort-Object -Property LastWriteTime -Descending)

if ($ListOnly) {
    if ($Snapshots.Count -eq 0) {
        Write-Host "No rollback snapshots found in $ReleasesDir."
        exit 0
    }
    Write-Host "Available rollback snapshots in ${ReleasesDir}:" -ForegroundColor Cyan
    foreach ($snap in $Snapshots) {
        $manifestPath = Join-Path $snap.FullName "release-manifest.json"
        $meta = ""
        if (Test-Path $manifestPath) {
            try {
                $m = Get-Content -Path $manifestPath -Raw -Encoding UTF8 | ConvertFrom-Json
                if ($m.git_sha) {
                    $shortSha = $m.git_sha
                    if ($shortSha.Length -gt 7) { $shortSha = $shortSha.Substring(0, 7) }
                    $meta = " [sha=$shortSha ref=$($m.git_ref)]"
                }
            } catch {
                $meta = ""
            }
        }
        Write-Host ("  - {0}  ({1}){2}" -f $snap.Name, $snap.LastWriteTime.ToString("yyyy-MM-dd HH:mm:ss"), $meta)
    }
    exit 0
}

if ($Snapshots.Count -eq 0) {
    throw "No rollback snapshots found in $ReleasesDir."
}

if ($SnapshotName.Trim()) {
    $TargetSnapshot = Join-Path $ReleasesDir $SnapshotName.Trim()
    if (-not (Test-Path $TargetSnapshot)) {
        throw "Rollback snapshot not found: $TargetSnapshot"
    }
} else {
    $TargetSnapshot = $Snapshots[0].FullName
}

$TargetResolved = (Resolve-Path $TargetSnapshot).Path
if (-not (Test-Path (Join-Path $TargetResolved "backend\app\main.py"))) {
    throw "Invalid rollback snapshot '$TargetResolved': missing backend\app\main.py."
}
if (-not (Test-Path (Join-Path $TargetResolved "frontend\dist\index.html"))) {
    throw "Invalid rollback snapshot '$TargetResolved': missing frontend\dist\index.html."
}

$DeployScript = Join-Path $PSScriptRoot "deploy-web20.ps1"
if (-not (Test-Path $DeployScript)) {
    throw "Deployment script not found: $DeployScript"
}

# Gene - Dec 16, 2026: Stage target snapshot outside _releases\ so pruning cannot delete it mid-rollback
$StageDir = Join-Path $env:TEMP ("myflo-rollback-" + [Guid]::NewGuid().ToString("N").Substring(0, 8))
Write-Host "Rolling back '$InstallResolved' to snapshot '$(Split-Path -Path $TargetResolved -Leaf)'..." -ForegroundColor Yellow

try {
    New-Item -ItemType Directory -Force -Path $StageDir | Out-Null
    $rcArgs = @($TargetResolved.TrimEnd("\"), $StageDir.TrimEnd("\"), "/MIR", "/R:3", "/W:2", "/NFL", "/NDL", "/NJH", "/NJS", "/NP")
    $null = & robocopy @rcArgs
    $rcCode = $LASTEXITCODE
    $global:LASTEXITCODE = 0
    if ($rcCode -ge 8) {
        throw "Robocopy staging failed for rollback snapshot (exit code $rcCode)."
    }

    $GitSha = ""
    $GitRef = ""
    $ManifestPath = Join-Path $StageDir "release-manifest.json"
    if (Test-Path $ManifestPath) {
        try {
            $Manifest = Get-Content -Path $ManifestPath -Raw -Encoding UTF8 | ConvertFrom-Json
            if ($Manifest.git_sha) { $GitSha = [string]$Manifest.git_sha }
            if ($Manifest.git_ref) { $GitRef = [string]$Manifest.git_ref }
        } catch {
            $GitSha = ""
        }
    }

    $DeployArgs = @{
        SourceDir           = $StageDir
        InstallDir          = $InstallResolved
        ServiceName         = $ServiceName
        Port                = $Port
        DeployedBy          = "manual-rollback"
        GitSha              = $GitSha
        GitRef              = $GitRef
        SkipBackup          = $false
        SkipHealthCheck     = [bool]$SkipHealthCheck
        AllowMissingService = [bool]$AllowMissingService
    }

    & $DeployScript @DeployArgs
} finally {
    if (Test-Path $StageDir) {
        Remove-Item -Path $StageDir -Recurse -Force -ErrorAction SilentlyContinue
    }
}
