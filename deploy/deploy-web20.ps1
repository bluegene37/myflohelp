# Gene - Dec 16, 2026: Automated zero-data-loss production deployment script for web20 (Windows PowerShell 5.1+ compatible)
param(
    [Parameter(Mandatory = $true)]
    [string]$SourceDir,
    [Parameter(Mandatory = $true)]
    [string]$InstallDir,
    [string]$ServiceName = "MyFloHelpCenter",
    [int]$Port = 0,
    [string]$ExternalHealthUrl = "",
    [int]$HealthTimeoutSeconds = 60,
    [int]$KeepRollbacks = 3,
    [switch]$ForcePipInstall,
    [switch]$SkipBackup,
    [switch]$SkipHealthCheck,
    [switch]$AllowMissingService,
    [string]$GitSha = "",
    [string]$GitRef = "",
    [string]$DeployedBy = "",
    [string]$WorkflowRunUrl = "",
    # Gene - Dec 21, 2026: idempotently seed web20 default uniPaaS source path and saved scan folder when unset
    [string]$DefaultUniPaaSSourceDir = "C:\Data\MV101Apps\MyFlo\source"
)

$ErrorActionPreference = "Stop"

function Resolve-EffectivePort {
    param(
        [string]$RootDir,
        [int]$ExplicitPort
    )
    if ($ExplicitPort -gt 0) {
        return $ExplicitPort
    }
    $envPath = Join-Path $RootDir ".env"
    if (Test-Path $envPath) {
        foreach ($line in (Get-Content -Path $envPath -ErrorAction SilentlyContinue)) {
            $trimmed = $line.Trim()
            if (-not $trimmed -or $trimmed.StartsWith("#")) {
                continue
            }
            if ($trimmed -match "^MYFLO_HELP_PORT\s*=\s*(\d+)(?:\s*#.*)?$") {
                return [int]$Matches[1]
            }
        }
    }
    return 8088
}

function Resolve-EffectiveDataDir {
    param([string]$RootDir)
    # Gene - Dec 26, 2026: Honor MYFLO_HELP_DATA_DIR in .env so pre-deploy backups and logs find custom data paths
    $defaultData = Join-Path $RootDir "data"
    $envPath = Join-Path $RootDir ".env"
    if (Test-Path $envPath) {
        foreach ($line in (Get-Content -Path $envPath -ErrorAction SilentlyContinue)) {
            $trimmed = $line.Trim()
            if (-not $trimmed -or $trimmed.StartsWith("#")) {
                continue
            }
            if ($trimmed -match "^MYFLO_HELP_DATA_DIR\s*=\s*(.+)$") {
                $rawVal = ($Matches[1] -replace "\s+#.*$", "").Trim().Trim("'`"")
                if ($rawVal) {
                    if ([System.IO.Path]::IsPathRooted($rawVal)) {
                        return $rawVal
                    }
                    return (Join-Path $RootDir $rawVal)
                }
            }
        }
    }
    return $defaultData
}

function Get-ServiceManagerMode {
    param([string]$Name)

    $svc = Get-Service -Name $Name -ErrorAction SilentlyContinue
    if ($svc) {
        $nssmCmd = Get-Command nssm -ErrorAction SilentlyContinue
        if ($nssmCmd) {
            $null = & nssm status $Name 2>$null
            $nssmExit = $LASTEXITCODE
            $global:LASTEXITCODE = 0
            if ($nssmExit -eq 0) {
                return "NSSM"
            }
        }
        return "WindowsService"
    }

    if (Get-Command Get-ScheduledTask -ErrorAction SilentlyContinue) {
        $task = Get-ScheduledTask -TaskName $Name -ErrorAction SilentlyContinue
        if ($task) {
            return "ScheduledTask"
        }
    }

    return "None"
}

function Invoke-RobocopyMirror {
    param(
        [string]$Src,
        [string]$Dst,
        [string[]]$ExcludeDirs = @()
    )
    if (-not (Test-Path $Src)) {
        throw "Source directory not found for mirror: $Src"
    }
    New-Item -ItemType Directory -Force -Path $Dst | Out-Null

    $srcClean = $Src.TrimEnd("\")
    $dstClean = $Dst.TrimEnd("\")
    $rcArgs = @($srcClean, $dstClean, "/MIR", "/R:3", "/W:2", "/NFL", "/NDL", "/NJH", "/NJS", "/NP")
    if ($ExcludeDirs -and $ExcludeDirs.Count -gt 0) {
        $rcArgs += "/XD"
        foreach ($ex in $ExcludeDirs) {
            $rcArgs += $ex
        }
    }

    $output = & robocopy @rcArgs
    $code = $LASTEXITCODE
    $global:LASTEXITCODE = 0
    if ($code -ge 8) {
        $detail = ($output | Out-String).Trim()
        throw "Robocopy failed copying '$Src' -> '$Dst' (exit code $code). $detail"
    }
}

function Sync-ReleasePayload {
    param(
        [string]$FromDir,
        [string]$ToDir
    )
    # Gene - Dec 16, 2026: Mirror only application code/assets/dist; never touch .env, data/, backups/, .venv/, or _releases/
    Invoke-RobocopyMirror -Src (Join-Path $FromDir "backend\app") -Dst (Join-Path $ToDir "backend\app") -ExcludeDirs @("__pycache__")
    Invoke-RobocopyMirror -Src (Join-Path $FromDir "backend\assets") -Dst (Join-Path $ToDir "backend\assets")

    $fromScripts = Join-Path $FromDir "backend\scripts"
    if (Test-Path $fromScripts) {
        Invoke-RobocopyMirror -Src $fromScripts -Dst (Join-Path $ToDir "backend\scripts") -ExcludeDirs @("__pycache__")
    }

    Invoke-RobocopyMirror -Src (Join-Path $FromDir "frontend\dist") -Dst (Join-Path $ToDir "frontend\dist")

    $fromDeploy = Join-Path $FromDir "deploy"
    if (Test-Path $fromDeploy) {
        Invoke-RobocopyMirror -Src $fromDeploy -Dst (Join-Path $ToDir "deploy") -ExcludeDirs @("wheels")
    }

    $filesToCopy = @(
        "backend\requirements.txt",
        "install.bat",
        "start.bat",
        "backup.bat",
        ".env.example",
        "README.md",
        # Gene - Dec, 22, 2026: root Vercel requirements.txt removed; backend\requirements.txt is already synced
        # "requirements.txt",
        "version.json",
        # "release-manifest.json"
        # Gene - Dec, 19, 2026: sync compiled Windows scanner binary with each deploy
        "release-manifest.json",
        "tools\unipaas-scanner\target\release\unipaas-scanner.exe"
    )
    foreach ($relPath in $filesToCopy) {
        $srcFile = Join-Path $FromDir $relPath
        if (Test-Path $srcFile) {
            $dstFile = Join-Path $ToDir $relPath
            $parentDir = Split-Path -Path $dstFile -Parent
            New-Item -ItemType Directory -Force -Path $parentDir | Out-Null
            Copy-Item -Path $srcFile -Destination $dstFile -Force
        }
    }
}

function Save-RollbackSnapshot {
    param(
        [string]$CurrentInstallDir,
        [string]$RollbackDir,
        [int]$MaxKeep
    )
    New-Item -ItemType Directory -Force -Path $RollbackDir | Out-Null

    $dirsToSave = @(
        @{ Rel = "backend\app"; Exclude = @("__pycache__") },
        @{ Rel = "backend\assets"; Exclude = @() },
        @{ Rel = "backend\scripts"; Exclude = @("__pycache__") },
        @{ Rel = "frontend\dist"; Exclude = @() },
        @{ Rel = "deploy"; Exclude = @("wheels") }
    )
    foreach ($item in $dirsToSave) {
        $srcPath = Join-Path $CurrentInstallDir $item.Rel
        if (Test-Path $srcPath) {
            Invoke-RobocopyMirror -Src $srcPath -Dst (Join-Path $RollbackDir $item.Rel) -ExcludeDirs $item.Exclude
        }
    }

    $filesToSave = @(
        "backend\requirements.txt",
        "install.bat",
        "start.bat",
        "backup.bat",
        ".env.example",
        "README.md",
        # Gene - Dec, 22, 2026: root Vercel requirements.txt removed; backend\requirements.txt is already synced
        # "requirements.txt",
        "version.json",
        # "release-manifest.json"
        # Gene - Dec, 19, 2026: keep previous scanner binary in rollback snapshots
        "release-manifest.json",
        "tools\unipaas-scanner\target\release\unipaas-scanner.exe"
    )
    foreach ($relPath in $filesToSave) {
        $srcFile = Join-Path $CurrentInstallDir $relPath
        if (Test-Path $srcFile) {
            $dstFile = Join-Path $RollbackDir $relPath
            $parentDir = Split-Path -Path $dstFile -Parent
            New-Item -ItemType Directory -Force -Path $parentDir | Out-Null
            Copy-Item -Path $srcFile -Destination $dstFile -Force
        }
    }

    $releasesRoot = Join-Path $CurrentInstallDir "_releases"
    if ($MaxKeep -gt 0 -and (Test-Path $releasesRoot)) {
        $existing = @(Get-ChildItem -Path $releasesRoot -Directory -Filter "rollback-*" | Sort-Object -Property LastWriteTime -Descending)
        if ($existing.Count -gt $MaxKeep) {
            $toDelete = $existing | Select-Object -Skip $MaxKeep
            foreach ($dir in $toDelete) {
                Remove-Item -Path $dir.FullName -Recurse -Force
                Write-Host "Pruned old rollback snapshot: $($dir.Name)"
            }
        }
    }
}

function Stop-AppService {
    param(
        [string]$Mode,
        [string]$Name,
        [string]$RootDir,
        [int]$ListenPort
    )
    Write-Host "Stopping '$Name' (mode: $Mode)..."
    if ($Mode -eq "NSSM") {
        $null = & nssm stop $Name 2>$null
        $global:LASTEXITCODE = 0
        $deadline = (Get-Date).AddSeconds(20)
        while ((Get-Date) -lt $deadline) {
            $svc = Get-Service -Name $Name -ErrorAction SilentlyContinue
            if (-not $svc -or $svc.Status -eq "Stopped") { break }
            Start-Sleep -Seconds 1
        }
    } elseif ($Mode -eq "WindowsService") {
        Stop-Service -Name $Name -Force -ErrorAction SilentlyContinue
        $deadline = (Get-Date).AddSeconds(20)
        while ((Get-Date) -lt $deadline) {
            $svc = Get-Service -Name $Name -ErrorAction SilentlyContinue
            if (-not $svc -or $svc.Status -eq "Stopped") { break }
            Start-Sleep -Seconds 1
        }
    } elseif ($Mode -eq "ScheduledTask") {
        Stop-ScheduledTask -TaskName $Name -ErrorAction SilentlyContinue
        $deadline = (Get-Date).AddSeconds(15)
        while ((Get-Date) -lt $deadline) {
            $task = Get-ScheduledTask -TaskName $Name -ErrorAction SilentlyContinue
            if (-not $task -or $task.State -ne "Running") { break }
            Start-Sleep -Seconds 1
        }
    }

    # Gene - Dec 16, 2026: Ensure lingering python/uvicorn/unipaas-scanner child processes under InstallDir release file locks
    $normRoot = (Resolve-Path $RootDir).Path.TrimEnd("\").ToLowerInvariant()
    Start-Sleep -Seconds 2

    $findStrays = {
        Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | Where-Object {
            $procName = $_.Name
            $exePath = $_.ExecutablePath
            $cmdLine = $_.CommandLine
            # Gene - Dec 26, 2026: Include unipaas-scanner.exe so scanner upgrades never hit file-in-use locks
            $isManagedExe = ($procName -match "^(python|uvicorn|unipaas-scanner).*\.exe$")
            if (-not $isManagedExe) { return $false }
            $inRoot = $false
            if ($exePath -and $exePath.ToLowerInvariant().Contains($normRoot)) { $inRoot = $true }
            if ($cmdLine -and $cmdLine.ToLowerInvariant().Contains($normRoot)) { $inRoot = $true }
            return $inRoot
        }
    }

    $strays = @(& $findStrays)
    if ($strays.Count -gt 0) {
        foreach ($proc in $strays) {
            Write-Host "Stopping lingering process PID $($proc.ProcessId) ($($proc.Name)) under $RootDir..."
            Stop-Process -Id $proc.ProcessId -Force -ErrorAction SilentlyContinue
        }
        $procDeadline = (Get-Date).AddSeconds(10)
        while ((Get-Date) -lt $procDeadline) {
            $remaining = @(& $findStrays)
            if ($remaining.Count -eq 0) { break }
            Start-Sleep -Milliseconds 500
        }
    }

    if ($ListenPort -gt 0 -and (Get-Command Get-NetTCPConnection -ErrorAction SilentlyContinue)) {
        $portDeadline = (Get-Date).AddSeconds(10)
        while ((Get-Date) -lt $portDeadline) {
            $listeners = @(Get-NetTCPConnection -LocalPort $ListenPort -State Listen -ErrorAction SilentlyContinue)
            if ($listeners.Count -eq 0) { break }
            Start-Sleep -Milliseconds 500
        }
    }
}

function Start-AppService {
    param(
        [string]$Mode,
        [string]$Name
    )
    Write-Host "Starting '$Name' (mode: $Mode)..."
    if ($Mode -eq "NSSM") {
        & nssm start $Name
        $exitCode = $LASTEXITCODE
        $global:LASTEXITCODE = 0
        if ($exitCode -ne 0) {
            Start-Sleep -Seconds 3
            $svc = Get-Service -Name $Name -ErrorAction SilentlyContinue
            if (-not $svc -or $svc.Status -ne "Running") {
                throw "nssm start '$Name' failed with exit code $exitCode."
            }
        }
    } elseif ($Mode -eq "WindowsService") {
        Start-Service -Name $Name
    } elseif ($Mode -eq "ScheduledTask") {
        Start-ScheduledTask -TaskName $Name
    } else {
        Write-Warning "No service or scheduled task found for '$Name'; skipping start (-AllowMissingService)."
    }
}

function Sync-PythonDependencies {
    param(
        [string]$RootDir,
        [switch]$Force
    )
    $venvDir = Join-Path $RootDir ".venv"
    $venvPy = Join-Path $venvDir "Scripts\python.exe"
    $venvPip = Join-Path $venvDir "Scripts\pip.exe"

    if (-not (Test-Path $venvPy)) {
        Write-Host "Creating Python virtual environment at $venvDir..."
        & python -m venv $venvDir
        if ($LASTEXITCODE -ne 0) {
            throw "Failed to create virtual environment at $venvDir."
        }
    }

    $reqFile = Join-Path $RootDir "backend\requirements.txt"
    if (-not (Test-Path $reqFile)) {
        throw "Requirements file not found: $reqFile"
    }

    $hashFile = Join-Path $venvDir ".requirements.sha256"
    $currentHash = (Get-FileHash -Path $reqFile -Algorithm SHA256).Hash.ToLowerInvariant()
    $storedHash = ""
    if (Test-Path $hashFile) {
        $storedHash = (Get-Content -Path $hashFile -Raw -ErrorAction SilentlyContinue).Trim().ToLowerInvariant()
    }

    if ($Force -or (-not (Test-Path $hashFile)) -or ($currentHash -ne $storedHash)) {
        $wheelsDir = Join-Path $RootDir "deploy\wheels"
        if (Test-Path $wheelsDir) {
            Write-Host "Installing Python dependencies from offline wheels..."
            & $venvPip install --no-index --find-links $wheelsDir -r $reqFile
        } else {
            Write-Host "Installing/updating Python dependencies from requirements.txt..."
            & $venvPip install -r $reqFile
        }
        if ($LASTEXITCODE -ne 0) {
            throw "pip install failed with exit code $LASTEXITCODE."
        }
        $utf8NoBom = New-Object System.Text.UTF8Encoding($false)
        [System.IO.File]::WriteAllText($hashFile, $currentHash, $utf8NoBom)
    } else {
        Write-Host "Python requirements unchanged (SHA-256 match); skipping pip install."
    }
}

function Wait-ForLocalHealth {
    param(
        [int]$LocalPort,
        [int]$TimeoutSeconds
    )
    $healthUrl = "http://127.0.0.1:$LocalPort/api/health"
    $spaUrl = "http://127.0.0.1:$LocalPort/"
    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)

    while ((Get-Date) -lt $deadline) {
        try {
            $health = Invoke-RestMethod -Uri $healthUrl -UseBasicParsing -TimeoutSec 5
            if ($health -and $health.status -eq "ok") {
                $spa = Invoke-WebRequest -Uri $spaUrl -UseBasicParsing -TimeoutSec 5
                if ($spa.StatusCode -eq 200 -and ($spa.Content -match '<!doctype html|<div id="app"')) {
                    return $health
                }
            }
        } catch {
            # Gene - Dec 16, 2026: Uvicorn may still be binding the port; retry until deadline
        }
        Start-Sleep -Seconds 2
    }
    return $null
}

# Gene - Dec 16, 2026: 1. Preflight Validation
$SourceResolved = (Resolve-Path $SourceDir).Path
if (-not (Test-Path (Join-Path $SourceResolved "backend\app\main.py"))) {
    throw "Invalid release payload '$SourceResolved': missing backend\app\main.py."
}
if (-not (Test-Path (Join-Path $SourceResolved "frontend\dist\index.html"))) {
    throw "Invalid release payload '$SourceResolved': missing frontend\dist\index.html."
}

if (-not (Test-Path $InstallDir)) {
    throw "Target InstallDir does not exist: '$InstallDir'. Verify WEB20_INSTALL_DIR."
}
$InstallResolved = (Resolve-Path $InstallDir).Path
if (-not (Test-Path (Join-Path $InstallResolved ".env"))) {
    throw "Target InstallDir '$InstallResolved' does not contain .env. Run install.bat first or verify WEB20_INSTALL_DIR."
}

$ServiceMode = Get-ServiceManagerMode -Name $ServiceName
if ($ServiceMode -eq "None" -and (-not $AllowMissingService)) {
    throw "Service or Scheduled Task '$ServiceName' was not found. Register it with deploy\install-service.ps1 or verify WEB20_SERVICE_NAME."
}

$EffectivePort = Resolve-EffectivePort -RootDir $InstallResolved -ExplicitPort $Port

Write-Host "=== Deploying myFLO Help Center to web20 ===" -ForegroundColor Green
Write-Host "SourceDir:   $SourceResolved"
Write-Host "InstallDir:  $InstallResolved"
Write-Host "Service:     $ServiceName ($ServiceMode)"
Write-Host "Port:        $EffectivePort"
if ($GitSha) { Write-Host "Git SHA:     $GitSha ($GitRef)" }

# Gene - Dec 16, 2026: 2. Hot Pre-Deploy Backup
$BackupFileName = ""
$DataDirResolved = Resolve-EffectiveDataDir -RootDir $InstallResolved
$DbPath = Join-Path $DataDirResolved "myflo_help.db"
if ((-not $SkipBackup) -and (Test-Path $DbPath)) {
    Write-Host "Creating hot pre-deploy SQLite + media backup..."
    $InstallBackupScript = Join-Path $InstallResolved "deploy\backup.ps1"
    $SourceBackupScript = Join-Path $SourceResolved "deploy\backup.ps1"
    # Gene - Dec 26, 2026: Prefer staged backup.ps1 (when it supports -RootDir) so a broken installed copy cannot block deploys
    $BackupScriptToRun = $null
    $BackupArgs = @{}
    if (Test-Path $SourceBackupScript) {
        $parseTokens = $null
        $parseErrors = $null
        $backupAst = [System.Management.Automation.Language.Parser]::ParseFile($SourceBackupScript, [ref]$parseTokens, [ref]$parseErrors)
        if ($backupAst -and (-not $parseErrors -or $parseErrors.Count -eq 0) -and $backupAst.ParamBlock) {
            foreach ($p in $backupAst.ParamBlock.Parameters) {
                if ($p.Name.VariablePath.UserPath -eq "RootDir") {
                    $BackupScriptToRun = $SourceBackupScript
                    $BackupArgs["RootDir"] = $InstallResolved
                    break
                }
            }
        }
    }
    if (-not $BackupScriptToRun) {
        if ((-not (Test-Path $InstallBackupScript)) -and (Test-Path $SourceBackupScript)) {
            New-Item -ItemType Directory -Force -Path (Join-Path $InstallResolved "deploy") | Out-Null
            Copy-Item -Path $SourceBackupScript -Destination $InstallBackupScript -Force
        }
        if (Test-Path $InstallBackupScript) {
            $BackupScriptToRun = $InstallBackupScript
        }
    }
    if ($BackupScriptToRun) {
        $global:LASTEXITCODE = 0
        & $BackupScriptToRun @BackupArgs
        if ($LASTEXITCODE -ne 0) {
            throw "Pre-deploy backup failed with exit code $LASTEXITCODE."
        }
        $BackupsDir = Join-Path $InstallResolved "backups"
        if (Test-Path $BackupsDir) {
            $LatestBak = Get-ChildItem -Path $BackupsDir -Filter "myflo-help-backup-*.zip" -File | Sort-Object -Property LastWriteTime -Descending | Select-Object -First 1
            if ($LatestBak) {
                $BackupFileName = $LatestBak.Name
            }
        }
    } else {
        Write-Warning "backup.ps1 not found; skipping pre-deploy backup."
    }
}

# Gene - Dec 16, 2026: 3. Create Rollback Snapshot
$Ts = Get-Date -Format "yyyyMMdd-HHmmss"
$RollbackDir = Join-Path $InstallResolved "_releases\rollback-$Ts"
Write-Host "Saving rollback snapshot to $RollbackDir..."
Save-RollbackSnapshot -CurrentInstallDir $InstallResolved -RollbackDir $RollbackDir -MaxKeep $KeepRollbacks

# Gene - Dec 16, 2026: 4. Stop -> Sync -> Migrate/Init -> Start -> Verify (with Auto-Rollback)
$Mutated = $false
$HealthResult = $null
try {
    Stop-AppService -Mode $ServiceMode -Name $ServiceName -RootDir $InstallResolved -ListenPort $EffectivePort
    $Mutated = $true

    Write-Host "Syncing release files into $InstallResolved..."
    Sync-ReleasePayload -FromDir $SourceResolved -ToDir $InstallResolved

    Sync-PythonDependencies -RootDir $InstallResolved -Force:$ForcePipInstall

    Write-Host "Running idempotent database initialization (app.init_db)..."
    $VenvPy = Join-Path $InstallResolved ".venv\Scripts\python.exe"
    $initArgs = @("-m", "app.init_db")
    if ($DefaultUniPaaSSourceDir -and $DefaultUniPaaSSourceDir.Trim()) {
        $trimmedUniPaaSDir = $DefaultUniPaaSSourceDir.Trim()
        $initArgs += "--default-schema-source-dir"
        $initArgs += $trimmedUniPaaSDir
        $dsXmlPath = Join-Path $trimmedUniPaaSDir "DataSources.xml"
        if (Test-Path $dsXmlPath) {
            Write-Host "uniPaaS source ready (DataSources.xml found): $trimmedUniPaaSDir" -ForegroundColor Green
        } elseif (Test-Path $trimmedUniPaaSDir) {
            Write-Warning "uniPaaS source folder exists but DataSources.xml was not found yet: $trimmedUniPaaSDir"
        } else {
            Write-Warning "uniPaaS source folder not found yet on this host (seeded as default for later): $trimmedUniPaaSDir"
        }
    }
    Push-Location (Join-Path $InstallResolved "backend")
    try {
        & $VenvPy @initArgs
        if ($LASTEXITCODE -ne 0) {
            throw "app.init_db failed with exit code $LASTEXITCODE."
        }
    } finally {
        Pop-Location
    }

    Start-AppService -Mode $ServiceMode -Name $ServiceName

    if (-not $SkipHealthCheck) {
        Write-Host "Waiting for local health check at http://127.0.0.1:$EffectivePort/api/health (timeout: ${HealthTimeoutSeconds}s)..."
        $HealthResult = Wait-ForLocalHealth -LocalPort $EffectivePort -TimeoutSeconds $HealthTimeoutSeconds
        if ($null -eq $HealthResult) {
            throw "Local health check timed out after $HealthTimeoutSeconds seconds on http://127.0.0.1:$EffectivePort/api/health."
        }
        Write-Host "Local health PASS (env=$($HealthResult.environment), status=$($HealthResult.status))." -ForegroundColor Green

        if ($ExternalHealthUrl -and $ExternalHealthUrl.Trim()) {
            $ExtUrl = $ExternalHealthUrl.Trim()
            Write-Host "Probing external IIS URL: $ExtUrl ..."
            try {
                [System.Net.ServicePointManager]::SecurityProtocol = [System.Net.ServicePointManager]::SecurityProtocol -bor [System.Net.SecurityProtocolType]::Tls12
                $ExtHealth = Invoke-RestMethod -Uri $ExtUrl -UseBasicParsing -TimeoutSec 10
                if ($ExtHealth -and $ExtHealth.status -eq "ok") {
                    Write-Host "External IIS health PASS ($ExtUrl)." -ForegroundColor Green
                } else {
                    Write-Warning "External IIS probe returned unexpected payload from $ExtUrl."
                }
            } catch {
                Write-Warning "External IIS probe to '$ExtUrl' did not succeed (this can happen due to split DNS or hairpin NAT on web20): $($_.Exception.Message)"
            }
        }
    }
} catch {
    $OrigErr = $_
    if ($Mutated -and (Test-Path $RollbackDir)) {
        Write-Warning "Deployment failed: $($OrigErr.Exception.Message)"
        Write-Warning "Initiating automatic rollback from $RollbackDir..."
        try {
            Stop-AppService -Mode $ServiceMode -Name $ServiceName -RootDir $InstallResolved -ListenPort $EffectivePort
            Sync-ReleasePayload -FromDir $RollbackDir -ToDir $InstallResolved
            # Gene - Dec 26, 2026: Guard pip rollback so a transient pip error never blocks restarting the rolled-back service
            try {
                Sync-PythonDependencies -RootDir $InstallResolved
            } catch {
                Write-Warning "Rollback dependency sync warning (continuing service restart): $($_.Exception.Message)"
            }
            Start-AppService -Mode $ServiceMode -Name $ServiceName
            if (-not $SkipHealthCheck) {
                $RbHealth = Wait-ForLocalHealth -LocalPort $EffectivePort -TimeoutSeconds $HealthTimeoutSeconds
                if ($RbHealth) {
                    Write-Warning "Automatic rollback succeeded and local service is healthy again."
                } else {
                    Write-Warning "Automatic rollback restored files and restarted service, but health check timed out."
                }
            } else {
                Write-Warning "Automatic rollback completed (health check skipped)."
            }
        } catch {
            Write-Warning "Automatic rollback encountered an error: $($_.Exception.Message)"
        }
    }
    throw $OrigErr
}

# Gene - Dec 16, 2026: 5. Record Deployment Metadata & GitHub Step Summary
$LogDir = Join-Path $DataDirResolved "logs"
New-Item -ItemType Directory -Force -Path $LogDir | Out-Null
$DeployedAtUtc = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
$HealthEnv = ""
if ($HealthResult -and $HealthResult.environment) {
    $HealthEnv = [string]$HealthResult.environment
}

$DeployMeta = [ordered]@{
    deployed_at_utc    = $DeployedAtUtc
    git_sha            = $GitSha
    git_ref            = $GitRef
    deployed_by        = $DeployedBy
    workflow_run_url   = $WorkflowRunUrl
    service_mode       = $ServiceMode
    service_name       = $ServiceName
    port               = $EffectivePort
    install_dir        = $InstallResolved
    rollback_snapshot  = (Split-Path -Path $RollbackDir -Leaf)
    backup_file        = $BackupFileName
    health_environment = $HealthEnv
}
$MetaPath = Join-Path $LogDir "last-deploy.json"
$Utf8NoBom = New-Object System.Text.UTF8Encoding($false)
[System.IO.File]::WriteAllText($MetaPath, ($DeployMeta | ConvertTo-Json -Depth 4), $Utf8NoBom)

if ($env:GITHUB_STEP_SUMMARY) {
    $SummaryLines = @(
        "### Deployed myFLO Help Center to web20",
        "",
        "| Field | Value |",
        "| :--- | :--- |",
        "| **Install Dir** | ``$InstallResolved`` |",
        "| **Service** | ``$ServiceName`` ($ServiceMode) |",
        "| **Port** | ``$EffectivePort`` |",
        "| **Git SHA** | ``$GitSha`` ($GitRef) |",
        "| **Deployed At (UTC)** | ``$DeployedAtUtc`` |",
        "| **Pre-Deploy Backup** | ``$BackupFileName`` |",
        "| **Rollback Snapshot** | ``$(Split-Path -Path $RollbackDir -Leaf)`` |",
        "| **Health Environment** | ``$HealthEnv`` |"
    )
    if ($DefaultUniPaaSSourceDir -and $DefaultUniPaaSSourceDir.Trim()) {
        $SummaryLines += "| **uniPaaS Source Dir** | ``$($DefaultUniPaaSSourceDir.Trim())`` |"
    }
    Add-Content -Path $env:GITHUB_STEP_SUMMARY -Value ($SummaryLines -join "`r`n") -Encoding UTF8
}

Write-Host "=== Deployment Complete ===" -ForegroundColor Green
