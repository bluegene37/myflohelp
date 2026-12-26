@echo off
REM Gene - Dec 12, 2026: One-click hot backup of SQLite database and deduplicated media folder
setlocal
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0deploy\backup.ps1" %*
set EXIT_CODE=%ERRORLEVEL%
REM Gene - Dec 26, 2026: Allow unattended runs via MYFLO_NO_PAUSE=1
if /I not "%MYFLO_NO_PAUSE%"=="1" pause
exit /b %EXIT_CODE%
