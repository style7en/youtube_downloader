@echo off
REM YouTube Downloader launcher (Windows)
REM Syncs dependencies with uv and runs the app

cd /d "%~dp0"

where uv >nul 2>nul
if errorlevel 1 (
    echo Error: uv not found. Please install it first: https://docs.astral.sh/uv/
    exit /b 1
)

echo Syncing dependencies...
uv sync
if errorlevel 1 (
    echo Dependency sync failed
    exit /b 1
)

echo Starting YouTube Downloader...
uv run python app.py
