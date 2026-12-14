@echo off
REM Gene - Dec 12, 2026: One-click launcher for myFLO Help Center (single-port FastAPI + Vue SPA)
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo Virtual environment not found. Running install.bat first...
    call "%~dp0install.bat"
    if %ERRORLEVEL% NEQ 0 exit /b %ERRORLEVEL%
)

set PORT=8088
if exist ".env" (
    for /f "usebackq tokens=1,* delims==" %%A in (".env") do (
        if /I "%%A"=="MYFLO_HELP_PORT" set PORT=%%B
    )
)

echo Starting myFLO Help Center on http://localhost:%PORT% ...
start "" "http://localhost:%PORT%"
cd /d "%~dp0backend"
"%~dp0.venv\Scripts\uvicorn.exe" app.main:app --host 0.0.0.0 --port %PORT%
