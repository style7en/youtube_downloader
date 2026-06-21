@echo off
REM YouTube 下载器启动脚本 (Windows)
REM 使用 uv 同步依赖并运行应用

cd /d "%~dp0"

where uv >nul 2>nul
if errorlevel 1 (
    echo 错误: 未找到 uv，请先安装: https://docs.astral.sh/uv/
    exit /b 1
)

echo 正在同步依赖...
uv sync
if errorlevel 1 (
    echo 依赖同步失败
    exit /b 1
)

echo 启动 YouTube 下载器...
uv run python app.py
