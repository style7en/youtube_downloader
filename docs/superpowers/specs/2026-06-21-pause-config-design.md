# 进度条归一、移除状态栏、暂停下载、配置持久化 — 设计文档

## 概述

四项改动：

1. **进度条归入条目** — 每个条目行自带一个短进度条，移除独立的下载进度区。
2. **移除状态栏** — 删除底部状态标签，提示信息写入日志区。
3. **暂停/继续下载** — 单个切换按钮，条目级暂停。
4. **配置持久化** — 项目目录 `config.json` 保存最后一次的 URL 和下载目录。

## 1. 进度条归入条目 (`app.py`)

- 移除独立的 `progress_frame`（「下载进度」区）。
- 条目列表中每个条目行包含：复选框（标题 + 时长） + 一个短进度条（`CTkProgressBar`，较窄宽度，置于复选框下方或右侧）。
- 解析后进度条创建并置 0；下载时更新对应行的进度条。
- 维护 `self.item_rows`：列表，每项为 `{"var": BooleanVar, "bar": CTkProgressBar, "item": dict}`。
- 进度回调定位条目行：回调字典的 `info_dict` 含 `webpage_url` / `original_url`，与条目 `url` 比对找到对应的进度条并更新。匹配不到时忽略该次更新（不报错）。

## 2. 移除状态栏 (`app.py`)

- 删除 `self.status` 标签及 `_set_status` 方法。
- 原先调用 `_set_status` 的位置改为调用 `_log` 写入日志区（解析状态、错误、完成提示等）。

## 3. 暂停/继续下载（条目级）

### UI

- 下载按钮改为单个切换按钮 `action_btn`，三态：
  - 未下载：文字「开始下载」，点击启动下载。
  - 下载中：文字「暂停」，点击设置暂停。
  - 已暂停：文字「继续」，点击清除暂停、继续剩余条目。
- 全部完成后恢复为「开始下载」。

### 核心逻辑 (`downloader.py`)

- `download_parallel(urls, quality, output_dir, max_workers, progress_hook, pause_event=None)`：
  - 改为基于队列 + worker 的调度：用 `queue.Queue` 装所有 URL，启动 `max_workers` 个 worker 线程。
  - 每个 worker 循环：取下一个 URL 前，若 `pause_event` 处于「暂停」状态则阻塞等待至恢复；然后取 URL 下载。
  - 约定：`pause_event` 为 `threading.Event`，**set 表示运行、clear 表示暂停**（这样初始 set 即正常运行；为 None 时视为始终运行）。
  - worker 在每次从队列取任务前调用 `pause_event.wait()`（若为 None 则跳过）。
  - 已在下载的条目不被中断，跑完为止；暂停只阻止 worker 领取新任务。
  - 所有队列任务完成后返回。
- 单条目失败不中断其余：worker 内 try/except 包裹下载，异常忽略。
- yt-dlp 的 `.part` 文件天然支持续传，继续下载同条目会断点续传。

## 4. 配置持久化 (`config.py`)

- 新增 `config.py`：
  - `CONFIG_PATH`：项目目录下 `config.json`（与 `config.py` 同目录）。
  - `load_config()`：读取并返回字典；文件不存在或 JSON 损坏时返回默认值 `{"last_url": "", "output_dir": <默认下载目录>}`。
  - `save_config(data)`：把字典写入 `config.json`（UTF-8，缩进 2）。
- 默认下载目录：`~/Downloads`。

### 集成 (`app.py`)

- 启动时 `load_config()`，用 `last_url` 预填 URL 输入框，用 `output_dir` 设为输出目录。
- 解析成功时保存当前 URL；选择文件夹时保存目录。两处都调用 `save_config`，写入两个键的当前值。

## 错误处理

- 解析失败、下载错误写入日志区。
- 配置文件损坏不崩溃，回退默认值。
- 未选条目就点开始：日志区提示「请至少选择一个条目」。

## 测试

- `config.py`：
  - `load_config` 读不存在的文件返回默认值（含 `last_url` 空串、`output_dir` 非空）。
  - `save_config` 后 `load_config` 能读回写入的值（用临时路径，patch `CONFIG_PATH`）。
  - 损坏的 JSON 文件 → `load_config` 返回默认值。
- `download_parallel` 带 `pause_event`：
  - `pause_event=None`：所有 URL 都被下载（沿用现有 mock 验证 download 调用次数）。
  - `pause_event` 已 set（运行态）：所有 URL 都被下载。
  - 验证签名兼容：不传 `pause_event` 时行为不变（默认参数）。
- UI 改动（进度条归入条目、移除状态栏、切换按钮）为视觉改动，靠 `ast` 语法检查 + `import app` 导入检查验证。
