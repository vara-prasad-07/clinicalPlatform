@echo off
setlocal DisableDelayedExpansion
if not "%~1"=="" set "STUDY_DIR=%~f1"
if "%~1"=="" set "STUDY_DIR="
cd /d "%~dp0" || exit /b 1
if defined STUDY_DIR (
    for %%F in (patients conditions medications observations) do (
        if not exist "%STUDY_DIR%\%%F.csv" (
            echo Missing %%F.csv. Pass the folder containing all four CSV files.
            exit /b 1
        )
    )
)
where npm.cmd >nul 2>&1 || (echo Install Node.js 22.12+ with npm. & exit /b 1)
if not exist ".venv\Scripts\python.exe" (
    python -m venv .venv || exit /b 1
)
set "PY=.venv\Scripts\python.exe"
"%PY%" -m pip install --disable-pip-version-check -q -r backend\requirements.txt || exit /b 1
call npm.cmd --prefix frontend ci --no-audit --no-fund || exit /b 1
call npm.cmd --prefix frontend run build || exit /b 1
set "APP=local_demo:app"
if defined STUDY_DIR (
    "%PY%" -m backend.pipeline --data "%STUDY_DIR%" || exit /b 1
    set "APP=backend.api:app"
)
echo Open http://127.0.0.1:8014/ when startup completes. Press Ctrl+C to stop.
"%PY%" -m uvicorn %APP% --host 127.0.0.1 --port 8014 --no-access-log
