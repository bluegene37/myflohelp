@echo off
REM Gene - Dec 12, 2026: One-click hot backup of SQLite database and deduplicated media folder
setlocal
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0deploy\backup.ps1" %*
pause
