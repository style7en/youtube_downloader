# 先解析再选择下载 — 设计文档

## 概述

修改现有 YouTube 下载器的交互流程。用户输入 URL 后，应用先解析链接、列出可下载的条目，用户手动勾选要下载的条目后再开始下载。

## 动机

当前流程输入 URL 即直接下载，用户无法预览播放列表内容或选择性下载其中部分视频。新流程让用户在下载前看到条目并自主选择。

## 新交互流程

1. 用户输入 URL（单视频或播放列表）
2. 点击「解析」按钮 → 后台解析链接
3. 应用列出所有可下载条目，每项一个复选框，默认全选
4. 用户勾选/取消勾选条目，可用「全选 / 全不选」按钮
5. 选择统一质量
6. 点击「下载」→ 下载所有勾选的条目

单视频与播放列表都先解析：单视频解析为单条目列表，播放列表解析为多条目列表。

## 核心逻辑变化 (`downloader.py`)

### 新增 `parse_url(url)`

- 使用 yt-dlp 的 `extract_info(url, download=False)`，配合 `extract_flat=True` 加速播放列表解析。
- 返回条目列表，每项为字典：`{"title": str, "duration": int|None, "url": str}`。
  - `url` 为单条目可直接下载的链接（播放列表中每项的 webpage_url 或 id 构造的链接）。
- 单视频返回单元素列表；播放列表返回多元素列表。
- 无效 URL 抛出 `ValueError`。

### 修改 `download()`

- 由接受单个 URL 改为接受**条目 URL 列表**：`download(urls, quality, output_dir, progress_hook)`。
- 逐个下载列表中的条目。
- 移除原有的 `playlist` 参数（解析阶段已展开播放列表）。
- `build_ydl_opts` 相应移除 `playlist` 参数，固定 `noplaylist=True`（每个 URL 都是单条目）。

## 界面变化 (`app.py`)

- 移除「下载播放列表」复选框（解析已自然处理）。
- 新增「解析」按钮：点击后在后台线程调用 `parse_url`，结果填充到可滚动列表区域。
- 条目列表区域：使用 `CTkScrollableFrame`，每个条目一行 = 复选框 + 标签「标题 (时长)」。
- 顶部「全选 / 全不选」两个按钮，解析后默认全选。
- 质量下拉框保留，下载时对所有选中条目统一生效。
- 「下载」按钮：下载当前勾选条目；解析完成前禁用。
- 进度条、状态文本、日志区域保留。

## 数据流

```
URL → parse_url() → 条目列表 [{title, duration, url}]
    → 填充勾选列表 → 用户勾选
    → 选中条目的 url 列表 → download(urls, quality, ...)
```

## 时长格式化

`downloader.py` 中提供独立函数 `format_duration(seconds)`：时长以秒为输入，返回 `MM:SS` 或 `HH:MM:SS` 字符串。输入为 None（如直播）时返回 `--:--`。

## 错误处理

- 解析失败（无效 URL、网络错误、私有/不可用视频）在状态/日志区提示，不崩溃。
- 下载阶段单个条目失败不中断其余条目（yt-dlp `ignoreerrors`），在日志区记录。
- 用户未勾选任何条目就点下载时，状态区提示「请至少选择一个条目」。

## 测试

- `parse_url` 用 mock 的 `YoutubeDL.extract_info` 测试两种返回结构：
  - 单视频（无 `entries` 字段）→ 返回单元素列表
  - 播放列表（有 `entries` 字段）→ 返回多元素列表
  - 无效 URL → 抛 `ValueError`
- `download` 改为接受列表后更新现有测试：
  - 传入多个 URL → `ydl.download` 以列表方式被调用
  - 空列表/无效情况
- `build_ydl_opts` 移除 `playlist` 参数后更新相关测试。
- 新增时长格式化函数 `format_duration` 的测试（含 None、秒、分、时三种情况）。
