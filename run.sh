#!/usr/bin/env bash
# YouTube 下载器启动脚本 (macOS / Linux / Git Bash)
# 使用 uv 同步依赖并运行应用
set -e

cd "$(dirname "$0")"

if ! command -v uv >/dev/null 2>&1; then
    echo "错误: 未找到 uv，请先安装: https://docs.astral.sh/uv/"
    exit 1
fi

echo "正在同步依赖..."
uv sync

echo "启动 YouTube 下载器..."
uv run python app.py
