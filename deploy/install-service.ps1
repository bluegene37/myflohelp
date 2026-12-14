# Gene - Dec 12, 2026: Auto-start Windows Service (via NSSM) or native Scheduled Task registration
param(
    [int]$Port = 8088,
    [string]$ServiceName = "MyFloHelpCenter"
)

$ErrorActionPreference = "Stop"
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$UvicornExe = Join-Path $Root ".venv\Scripts\uvicorn.exe"
$BackendDir = Join-Path $Root "backend"
$LogDir = Join-Path $Root "data\logs"
New-Item -ItemType Directory -Force -Path $LogDir | Out-Null

$Nssm = Get-Command nssm -ErrorAction SilentlyContinue
if ($Nssm) {
    Write-Host "Installing Windows Service '$ServiceName' via NSSM..."
    & nssm install $ServiceName $UvicornExe "app.main:app --host 127.0.0.1 --port $Port"
    & nssm set $ServiceName AppDirectory $BackendDir
    & nssm set $ServiceName AppStdout (Join-Path $LogDir "service-out.log")
    & nssm set $ServiceName AppStderr (Join-Path $LogDir "service-err.log")
    & nssm set $ServiceName Start SERVICE_AUTO_START
    & nssm start $ServiceName
    Write-Host "Service '$ServiceName' started." -ForegroundColor Green
} else {
    Write-Host "NSSM not found; registering auto-start Windows Scheduled Task '$ServiceName'..."
    $Action = New-ScheduledTaskAction -Execute $UvicornExe -Argument "app.main:app --host 127.0.0.1 --port $Port" -WorkingDirectory $BackendDir
    $Trigger = New-ScheduledTaskTrigger -AtStartup
    $Settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1)
    Register-ScheduledTask -TaskName $ServiceName -Action $Action -Trigger $Trigger -Settings $Settings -User "SYSTEM" -RunLevel Highest -Force | Out-Null
    Start-ScheduledTask -TaskName $ServiceName
    Write-Host "Scheduled Task '$ServiceName' registered and started." -ForegroundColor Green
}
