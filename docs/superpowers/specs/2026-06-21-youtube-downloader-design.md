# YouTube 下载器 — 设计文档

## 概述

一个基于 Python 的桌面 GUI 应用，用于从 YouTube 下载视频。支持下载单个视频、下载整个播放列表，并允许用户选择视频质量。

## 技术栈

- **语言/运行时**: Python
- **GUI 框架**: CustomTkinter（基于 Tkinter 的现代化主题组件）
- **下载引擎**: yt-dlp
- **媒体处理**: ffmpeg（用于合并高质量视频+音频，以及 MP3 转换）

## 功能需求

1. **下载单个视频** — 输入视频 URL 并下载
2. **下载播放列表** — 输入播放列表 URL，勾选选项后下载全部条目
3. **选择视频质量** — 从预设列表中选择

## 界面布局（单窗口）

- URL 输入框（接受视频 URL 或播放列表 URL）
- 质量下拉框：最佳、1080p、720p、480p、仅音频 (MP3)
- "下载播放列表" 复选框（勾选时下载播放列表 URL 中的全部条目）
- 输出文件夹选择器（默认为 `~/Downloads`）
- 下载按钮
- 进度条 + 状态文本（显示百分比、当前文件、播放列表 "第 x 个 / 共 y 个"）
- 日志/输出区域

## 架构（3 个文件）

- `downloader.py` — 封装 yt-dlp 的核心逻辑。根据质量预设构建格式字符串，执行下载，通过回调报告进度。不涉及 GUI，可独立测试。
- `app.py` — CustomTkinter 图形界面。在后台线程运行下载以保持 UI 响应；通过回调更新进度。
- `requirements.txt` — `yt-dlp`、`customtkinter`。

## 质量 → yt-dlp 格式映射

| 预设 | yt-dlp format 字符串 |
|------|---------------------|
| 最佳 | `bestvideo+bestaudio/best` |
| 1080p | `bestvideo[height<=1080]+bestaudio/best[height<=1080]` |
| 720p | `bestvideo[height<=720]+bestaudio/best[height<=720]` |
| 480p | `bestvideo[height<=480]+bestaudio/best[height<=480]` |
| 仅音频 (MP3) | `bestaudio` + MP3 后处理器 |

## ffmpeg 处理

应用启动时检测 ffmpeg 是否在 PATH 中。若缺失，显示警告横幅，说明 MP3 和高质量合并功能将不可用，但应用仍可运行。

## 错误处理

捕获无效 URL、网络错误和不可用格式等异常，并在状态/日志区域显示，而非直接崩溃。

## 测试

- `downloader.py` 核心逻辑可独立于 GUI 进行单元测试（格式字符串构建、URL 校验、ffmpeg 检测）。
