#!/usr/bin/env bash
# YouTube Downloader launcher (macOS / Linux / Git Bash)
# Syncs dependencies with uv and runs the app
set -e

cd "$(dirname "$0")"

if ! command -v uv >/dev/null 2>&1; then
    echo "Error: uv not found. Please install it first: https://docs.astral.sh/uv/"
    exit 1
fi

echo "Syncing dependencies..."
uv sync

echo "Starting YouTube Downloader..."
uv run python app.py
