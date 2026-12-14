@echo off
REM Gene - Dec 12, 2026: One-click installer for myFLO Help Center (portable to any Windows server)
setlocal
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0deploy\install.ps1" %*
if %ERRORLEVEL% NEQ 0 (
    echo.
    echo [ERROR] Installation failed. Review the output above.
    pause
    exit /b %ERRORLEVEL%
)
echo.
pause
