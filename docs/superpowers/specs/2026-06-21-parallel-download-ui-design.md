# 并行下载、跳过重复、UI 宽度自适应 — 设计文档

## 概述

为 YouTube 下载器增加三项改进：

1. **并行下载** — 同时下载多个选中条目，并行数可由用户选择。
2. **跳过重复** — 下载目录已存在同名文件时不重复下载。
3. **UI 宽度自适应** — 窗口最大化/缩放时，主要控件随窗口宽度拉伸。

## 1. 并行下载

### 核心逻辑 (`downloader.py`)

- 新增 `download_parallel(urls, quality, output_dir, max_workers, progress_hook)`：
  - 使用 `concurrent.futures.ThreadPoolExecutor(max_workers=max_workers)`。
  - 每个 URL 提交一个任务，任务内创建独立的 `yt_dlp.YoutubeDL` 实例下载该单个 URL。
  - 空列表抛 `ValueError("没有要下载的条目")`。
  - 等待所有任务完成后返回。
- 保留现有 `download(urls, quality, output_dir, progress_hook)` 函数不变（现有测试依赖它）。UI 改为调用 `download_parallel`。
- 进度回调：yt-dlp 在 hook 字典中提供 `filename` / `info_dict`，UI 可据此区分文件，实现每文件独立进度条。回调可能从多个工作线程触发，GUI 侧通过 `self.after(0, ...)` 调度到主线程，保证线程安全。

### 并行数控制 (UI)

- 新增「并行数」下拉框，可选 1-5，默认 3。
- 下载时把所选并行数作为 `max_workers` 传给 `download_parallel`。

## 2. 跳过重复下载

- 采用 yt-dlp 默认行为：同名文件已存在即跳过（不校验文件大小）。
- 在 `build_ydl_opts` 显式设置 `"overwrites": False`，确保该行为明确、不被意外覆盖。
- yt-dlp 跳过已存在文件时不触发进度 hook，而是输出到其 logger。无需额外 UI 处理：被跳过的文件不会占用进度条，整体下载正常完成。

## 3. UI 宽度自适应

### 布局改造 (`app.py`)

- `_build_ui` 从 `pack`（带固定 `width`）改为 `grid` 布局。
- 主窗口设置 `grid_columnconfigure(0, weight=1)`，使第 0 列随窗口宽度伸展。
- 各主要控件用 `sticky="ew"` 横向填充，去掉固定 `width=640/520`：
  - URL 输入框（在其行内用 grid，输入框列 weight=1）
  - 条目列表 `CTkScrollableFrame`
  - 进度区域容器
  - 状态标签、日志框
- 高度保持固定（仅宽度自适应）。

## 每文件独立进度条 (UI)

- 下载区改为一个容器 `CTkScrollableFrame`（或 Frame），下载开始时为每个进行中的文件动态创建一行：文件名标签 + `CTkProgressBar`。
- 进度回调按文件名定位对应进度条并更新其百分比。
- 文件下载完成（finished）时，该行进度条置满并在日志区记录完成。
- 一轮下载开始前清空进度区。

### 进度回调到 UI 的映射

- 回调字典含 `filename`，UI 维护 `dict[文件名 -> (进度条, 标签)]`。
- 首次见到某文件名时动态创建该行控件。
- `downloading` 状态更新对应进度条；`finished` 状态置满并记录日志。

## 错误处理

- 单个文件下载失败不应中断其他并行任务：`build_ydl_opts` 已设 `ignoreerrors=True`；`download_parallel` 中单任务异常被捕获并通过回调/日志报告，不向上抛出导致整体中断。
- 用户未选条目就点下载：UI 提示「请至少选择一个条目」（沿用现有逻辑）。

## 测试

- `download_parallel`：
  - mock `downloader.yt_dlp.YoutubeDL`，传入多个 URL，验证每个 URL 各触发一次 `YoutubeDL.download`。
  - 空列表抛 `ValueError`。
  - 验证传入的 `max_workers` 被用于 ThreadPoolExecutor（通过 patch `ThreadPoolExecutor` 断言其以该值被构造）。
- `build_ydl_opts`：新增断言 `opts["overwrites"] is False`。
- UI 布局与每文件进度条为视觉改动，靠 `ast` 语法检查 + `import app` 导入检查验证，不写自动化 GUI 测试。
