@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -m tools.sfx %*
) else (
    python -m tools.sfx %*
)
exit /b %errorlevel%
