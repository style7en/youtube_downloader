# YouTube 下载器

一个基于 Python + CustomTkinter 的桌面 GUI 应用，用于从 YouTube 下载视频和播放列表。

## 功能

- 解析链接后列出全部条目，手动勾选要下载的内容（单视频和播放列表均支持）
- 视频质量预设：最佳 / 1080p / 720p / 480p / 仅音频 (MP3)
- 并行下载（同时下载数 1–5 可选）
- 暂停 / 继续下载（条目级：正在下载的条目跑完，未开始的等待恢复）
- 每个条目独立进度条，失败/成功逐条上报
- 网络抖动自动重试（10 次），yt-dlp 的 warning / error 直接显示在日志区
- 自动跳过下载目录中已存在的同名文件
- 通过浏览器 cookies 或导出的 cookies.txt 文件登录 YouTube，绕过反爬虫限制
- 记住最后一次的 URL、下载目录和 cookies 选择（`config.json`）
- 窗口宽度自适应

## 依赖

### 必需

- Python ≥ 3.9
- [uv](https://docs.astral.sh/uv/)（项目用 uv 管理）
- [Node.js](https://nodejs.org/) ≥ 22 — yt-dlp 需要 JS 运行时来解算 YouTube 的反爬虫挑战。**未安装则无法下载 YouTube。**

### 可选

- [ffmpeg](https://ffmpeg.org/) — 高质量视频/音频合并、MP3 转换。未安装时应用仍可运行但功能受限。

```bash
# Windows
winget install OpenJS.NodeJS  ffmpeg
# macOS
brew install node ffmpeg
# Linux
sudo apt install nodejs ffmpeg
```

## 运行

```bash
# Windows
run.bat

# macOS / Linux / Git Bash
uv sync && uv run python app.py
```

脚本会自动 `uv sync` 同步依赖并启动应用。

## 使用

1. 粘贴视频或播放列表 URL，点击「解析」
2. 应用列出全部条目（默认全选），可勾选/取消，亦可「全选 / 全不选」
3. 选择视频质量与并行数
4. （可选）选择输出文件夹，默认 `~/Downloads`
5. 点击「开始下载」；下载中按钮变「暂停」/「继续」

### 关于 cookies

YouTube 现在普遍要求登录态。下拉框中选择获取方式：

- **None** — 不带 cookies（多数视频会失败）
- **chrome / edge / firefox / brave** — 自动从浏览器读取登录态。注意：Windows 上 Edge/Chrome 运行时数据库被锁定，需先关闭浏览器或以管理员身份运行
- **文件...** — 选择手动导出的 `cookies.txt`（**推荐**：用浏览器扩展如 Get cookies.txt 导出，最稳定）。应用会自动过滤、清理仅 `youtube.com` 相关条目

## 故障排除

- **`Sign in to confirm you're not a bot`** — 没有有效 cookies。导出 cookies.txt 并选择「文件...」模式
- **`n challenge solving failed` / `Only images are available`** — 未启用 Node.js JS 运行时。确保 `node` 在 PATH 中且版本 ≥ 22
- **`Got error: N bytes read, M more expected`** — 网络中断。应用已自动重试 10 次仍失败时，可降低并行数（建议 1–2）或检查代理稳定性
- **下载完成但只剩 `.part` 和未合并的音视频** — ffmpeg 合并失败。检查是否安装 ffmpeg，磁盘空间是否充足

## 测试

```bash
uv run pytest tests/ -v
```

## 项目结构

- `downloader.py` — 核心下载逻辑（质量映射、URL 解析、cookies 处理、并行下载、暂停）
- `app.py` — CustomTkinter 图形界面
- `config.py` — 配置读写
- `tests/` — 单元测试
- `run.bat` — 启动脚本
