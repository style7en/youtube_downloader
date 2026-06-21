# 进度条归一、暂停下载、配置持久化 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 把下载进度条合入条目列表、移除状态栏、添加暂停/继续切换按钮（条目级）、用 `config.json` 持久化最后一次的 URL 和下载目录。

**Architecture:** `config.py` 新建一个简单的 JSON 配置读写模块。`downloader.py` 的 `download_parallel` 改为基于队列+worker 调度并支持 `pause_event`（threading.Event，set=运行/clear=暂停）。`app.py` 重写：条目行内含进度条、移除状态栏、单切换按钮三态、启动/选目录时读写配置。

**Tech Stack:** Python, threading, queue, json, yt-dlp, customtkinter, pytest

---

## File Structure

- `config.py` — 新建：`CONFIG_PATH`、`load_config()`、`save_config()`
- `downloader.py` — 修改 `download_parallel`：增加 `pause_event=None` 参数，改为 queue + worker 调度
- `app.py` — 重写 GUI：条目行带进度条、移除状态栏、切换按钮、配置加载/保存
- `tests/test_config.py` — 新建配置模块测试
- `tests/test_downloader.py` — 更新 `download_parallel` 测试以覆盖 pause_event

---

### Task 1: 配置模块 `config.py`

**Files:**
- Create: `config.py`
- Create: `tests/test_config.py`

- [ ] **Step 1: 写失败的测试**

写入 `tests/test_config.py`：

```python
import json
from unittest.mock import patch

import config


def test_load_config_missing_file_returns_defaults(tmp_path):
    fake_path = tmp_path / "config.json"
    with patch.object(config, "CONFIG_PATH", str(fake_path)):
        data = config.load_config()
    assert data["last_url"] == ""
    assert data["output_dir"]


def test_save_then_load_roundtrip(tmp_path):
    fake_path = tmp_path / "config.json"
    with patch.object(config, "CONFIG_PATH", str(fake_path)):
        config.save_config({"last_url": "https://youtu.be/abc", "output_dir": "/tmp/out"})
        data = config.load_config()
    assert data["last_url"] == "https://youtu.be/abc"
    assert data["output_dir"] == "/tmp/out"


def test_load_config_corrupt_json_returns_defaults(tmp_path):
    fake_path = tmp_path / "config.json"
    fake_path.write_text("not valid json{", encoding="utf-8")
    with patch.object(config, "CONFIG_PATH", str(fake_path)):
        data = config.load_config()
    assert data["last_url"] == ""
    assert data["output_dir"]
```

- [ ] **Step 2: 运行测试确认失败**

Run: `uv run pytest tests/test_config.py -v`
Expected: FAIL（ModuleNotFoundError: No module named 'config'）

- [ ] **Step 3: 实现 config.py**

写入 `config.py`：

```python
import json
import os

CONFIG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json")


def _defaults():
    return {
        "last_url": "",
        "output_dir": os.path.join(os.path.expanduser("~"), "Downloads"),
    }


def load_config():
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return _defaults()
    merged = _defaults()
    if isinstance(data, dict):
        merged.update({k: v for k, v in data.items() if k in merged})
    return merged


def save_config(data):
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
```

- [ ] **Step 4: 运行测试确认通过**

Run: `uv run pytest tests/test_config.py -v`
Expected: PASS（3 passed）

- [ ] **Step 5: 提交**

```bash
git add config.py tests/test_config.py
git commit -m "feat: 添加配置文件读写模块"
```

---

### Task 2: download_parallel 支持 pause_event

**Files:**
- Modify: `downloader.py`
- Test: `tests/test_downloader.py`

- [ ] **Step 1: 写失败的测试**

在 `tests/test_downloader.py` 顶部 import 区加入 `threading`：

```python
import threading
```

在文件末尾追加测试：

```python
@patch("downloader.yt_dlp.YoutubeDL")
def test_download_parallel_pause_event_running(mock_ydl):
    """pause_event 处于 set（运行）时，所有 URL 都被下载。"""
    instance = MagicMock()
    mock_ydl.return_value.__enter__.return_value = instance
    pause_event = threading.Event()
    pause_event.set()
    urls = ["https://youtu.be/v1", "https://youtu.be/v2"]
    download_parallel(urls, "最佳", "/tmp", 2, None, pause_event=pause_event)
    assert instance.download.call_count == 2


@patch("downloader.yt_dlp.YoutubeDL")
def test_download_parallel_pause_event_none_still_works(mock_ydl):
    """不传 pause_event 时（默认 None），所有 URL 都被下载。"""
    instance = MagicMock()
    mock_ydl.return_value.__enter__.return_value = instance
    urls = ["https://youtu.be/v1", "https://youtu.be/v2"]
    download_parallel(urls, "最佳", "/tmp", 2, None)
    assert instance.download.call_count == 2
```

注意：测试中**不验证暂停状态阻塞**，因为这需要异步控制 worker 与 event 的时序，复杂且脆弱。仅验证：(a) 接口接受新参数；(b) 不传或运行态下行为正常；(c) 现有 `test_download_parallel_downloads_each_url` 等仍通过（向后兼容）。

- [ ] **Step 2: 运行测试确认失败**

Run: `uv run pytest tests/test_downloader.py -k pause_event -v`
Expected: FAIL（TypeError: download_parallel() got an unexpected keyword argument 'pause_event'）

- [ ] **Step 3: 实现**

修改 `downloader.py`，先在顶部 import 加入：

```python
import queue
import threading
```

然后用以下代码替换 `download_parallel` 与 `_download_one`：

```python
def _download_one(url, quality, output_dir, progress_hook):
    opts = build_ydl_opts(quality, output_dir, progress_hook)
    with yt_dlp.YoutubeDL(opts) as ydl:
        ydl.download([url])


def download_parallel(urls, quality, output_dir, max_workers, progress_hook, pause_event=None):
    if not urls:
        raise ValueError("没有要下载的条目")

    task_queue = queue.Queue()
    for url in urls:
        task_queue.put(url)

    def worker():
        while True:
            if pause_event is not None:
                pause_event.wait()
            try:
                url = task_queue.get_nowait()
            except queue.Empty:
                return
            try:
                _download_one(url, quality, output_dir, progress_hook)
            except Exception:
                pass
            finally:
                task_queue.task_done()

    threads = [threading.Thread(target=worker, daemon=True) for _ in range(max_workers)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
```

注意：移除了 `ThreadPoolExecutor` 的使用，因此 `test_download_parallel_uses_max_workers`（patch 了 `ThreadPoolExecutor`）会失败。下一步会一并更新该测试。

- [ ] **Step 4: 更新过时的测试**

替换 `tests/test_downloader.py` 中 `test_download_parallel_uses_max_workers` 为以下（验证 worker 数量等于 max_workers）：

```python
@patch("downloader.threading.Thread")
@patch("downloader.yt_dlp.YoutubeDL")
def test_download_parallel_uses_max_workers(mock_ydl, mock_thread):
    instance = MagicMock()
    mock_ydl.return_value.__enter__.return_value = instance
    mock_thread.return_value = MagicMock()
    download_parallel(["https://youtu.be/v1"], "最佳", "/tmp", 4, None)
    assert mock_thread.call_count == 4
```

也可以删除 `concurrent.futures` 相关 import（已不再使用）。修改 `downloader.py` 顶部，删掉这一行：

```python
from concurrent.futures import ThreadPoolExecutor
```

- [ ] **Step 5: 运行全部测试确认通过**

Run: `uv run pytest tests/ -v`
Expected: 全部 PASS

- [ ] **Step 6: 提交**

```bash
git add downloader.py tests/test_downloader.py
git commit -m "feat: download_parallel 改为队列+worker 并支持 pause_event"
```

---

### Task 3: 重写 app.py — 进度条归一、移除状态栏、切换按钮、配置集成

**Files:**
- Modify: `app.py`（整体替换）

- [ ] **Step 1: 替换 app.py 内容**

完整写入以下内容到 `app.py`：

```python
import os
import threading
import customtkinter as ctk
from tkinter import filedialog

import config
import downloader

ctk.set_appearance_mode("system")
ctk.set_default_color_theme("blue")


class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("YouTube 下载器")
        self.geometry("680x620")
        self.minsize(560, 540)

        cfg = config.load_config()
        self.output_dir = cfg["output_dir"]
        self._last_url = cfg["last_url"]

        self.item_rows = []
        self.pause_event = threading.Event()
        self.pause_event.set()
        self.download_state = "idle"

        self.grid_columnconfigure(0, weight=1)
        self._build_ui()
        if not downloader.has_ffmpeg():
            self._log("⚠ 未检测到 ffmpeg：MP3 转换和高质量合并将不可用。")
        if self._last_url:
            self.url_entry.insert(0, self._last_url)

    def _build_ui(self):
        pad = {"padx": 12, "pady": 4}
        row = 0

        ctk.CTkLabel(self, text="视频 / 播放列表 URL").grid(row=row, column=0, sticky="w", **pad)
        row += 1

        url_row = ctk.CTkFrame(self)
        url_row.grid(row=row, column=0, sticky="ew", **pad)
        url_row.grid_columnconfigure(0, weight=1)
        self.url_entry = ctk.CTkEntry(url_row)
        self.url_entry.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        self.parse_btn = ctk.CTkButton(url_row, text="解析", width=100, command=self._start_parse)
        self.parse_btn.grid(row=0, column=1)
        row += 1

        sel_row = ctk.CTkFrame(self)
        sel_row.grid(row=row, column=0, sticky="ew", **pad)
        ctk.CTkButton(sel_row, text="全选", width=80, command=self._select_all).pack(side="left", padx=(0, 8))
        ctk.CTkButton(sel_row, text="全不选", width=80, command=self._select_none).pack(side="left")
        row += 1

        self.items_frame = ctk.CTkScrollableFrame(self, height=260, label_text="条目列表")
        self.items_frame.grid(row=row, column=0, sticky="ew", **pad)
        self.items_frame.grid_columnconfigure(0, weight=1)
        row += 1

        opt_row = ctk.CTkFrame(self)
        opt_row.grid(row=row, column=0, sticky="ew", **pad)
        ctk.CTkLabel(opt_row, text="质量").pack(side="left", padx=(0, 8))
        self.quality_menu = ctk.CTkOptionMenu(opt_row, values=list(downloader.QUALITY_PRESETS.keys()))
        self.quality_menu.pack(side="left")
        ctk.CTkLabel(opt_row, text="并行数").pack(side="left", padx=(16, 8))
        self.workers_menu = ctk.CTkOptionMenu(opt_row, values=["1", "2", "3", "4", "5"])
        self.workers_menu.set("3")
        self.workers_menu.pack(side="left")
        row += 1

        folder_row = ctk.CTkFrame(self)
        folder_row.grid(row=row, column=0, sticky="ew", **pad)
        folder_row.grid_columnconfigure(0, weight=1)
        self.folder_label = ctk.CTkLabel(folder_row, text=self.output_dir, anchor="w")
        self.folder_label.grid(row=0, column=0, sticky="ew")
        ctk.CTkButton(folder_row, text="选择文件夹", width=100, command=self._choose_folder).grid(row=0, column=1)
        row += 1

        self.action_btn = ctk.CTkButton(self, text="开始下载", command=self._on_action_click, state="disabled")
        self.action_btn.grid(row=row, column=0, **pad)
        row += 1

        self.logbox = ctk.CTkTextbox(self, height=120)
        self.logbox.grid(row=row, column=0, sticky="ew", **pad)
        self.grid_rowconfigure(row, weight=1)

    def _save_config(self):
        config.save_config({
            "last_url": self.url_entry.get().strip(),
            "output_dir": self.output_dir,
        })

    def _choose_folder(self):
        folder = filedialog.askdirectory(initialdir=self.output_dir)
        if folder:
            self.output_dir = folder
            self.folder_label.configure(text=folder)
            self._save_config()

    def _log(self, msg):
        self.logbox.insert("end", msg + "\n")
        self.logbox.see("end")

    def _clear_items(self):
        for child in self.items_frame.winfo_children():
            child.destroy()
        self.item_rows = []

    def _populate_items(self, items):
        self._clear_items()
        for item in items:
            row_frame = ctk.CTkFrame(self.items_frame, fg_color="transparent")
            row_frame.pack(fill="x", pady=2)
            row_frame.grid_columnconfigure(0, weight=1)
            var = ctk.BooleanVar(value=True)
            text = f"{item['title']} ({downloader.format_duration(item['duration'])})"
            cb = ctk.CTkCheckBox(row_frame, text=text, variable=var)
            cb.grid(row=0, column=0, sticky="w")
            bar = ctk.CTkProgressBar(row_frame, height=6)
            bar.set(0)
            bar.grid(row=1, column=0, sticky="ew", padx=(28, 0), pady=(2, 0))
            self.item_rows.append({"var": var, "bar": bar, "item": item})
        if items:
            self.action_btn.configure(state="normal")

    def _select_all(self):
        for r in self.item_rows:
            r["var"].set(True)

    def _select_none(self):
        for r in self.item_rows:
            r["var"].set(False)

    def _start_parse(self):
        url = self.url_entry.get().strip()
        if not downloader.is_valid_url(url):
            self._log("✗ 请输入有效的 URL")
            return
        self.parse_btn.configure(state="disabled")
        self.action_btn.configure(state="disabled")
        self._clear_items()
        self._log("正在解析...")
        threading.Thread(target=self._run_parse, args=(url,), daemon=True).start()

    def _run_parse(self, url):
        try:
            items = downloader.parse_url(url)
            self.after(0, lambda: self._populate_items(items))
            self.after(0, lambda: self._log(f"解析完成，共 {len(items)} 个条目"))
            self.after(0, self._save_config)
        except Exception as e:
            msg = str(e)
            self.after(0, lambda: self._log(f"✗ 解析失败: {msg}"))
        finally:
            self.after(0, lambda: self.parse_btn.configure(state="normal"))

    def _find_row_by_url(self, url):
        if not url:
            return None
        for r in self.item_rows:
            if r["item"]["url"] == url:
                return r
        return None

    def _progress_hook(self, d):
        info = d.get("info_dict") or {}
        url = info.get("webpage_url") or info.get("original_url")
        row = self._find_row_by_url(url)
        if row is None:
            return
        if d["status"] == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            done = d.get("downloaded_bytes", 0)
            frac = (done / total) if total else 0
            self.after(0, lambda: row["bar"].set(frac))
        elif d["status"] == "finished":
            name = os.path.basename(d.get("filename", ""))
            self.after(0, lambda: row["bar"].set(1.0))
            self.after(0, lambda: self._log(f"✓ 完成: {name}"))

    def _set_action_state(self, state):
        self.download_state = state
        if state == "idle":
            self.action_btn.configure(text="开始下载", state="normal" if self.item_rows else "disabled")
        elif state == "running":
            self.action_btn.configure(text="暂停", state="normal")
        elif state == "paused":
            self.action_btn.configure(text="继续", state="normal")

    def _on_action_click(self):
        if self.download_state == "idle":
            self._start_download()
        elif self.download_state == "running":
            self.pause_event.clear()
            self._set_action_state("paused")
            self._log("已暂停（正在下载的条目会跑完）")
        elif self.download_state == "paused":
            self.pause_event.set()
            self._set_action_state("running")
            self._log("已继续")

    def _start_download(self):
        urls = [r["item"]["url"] for r in self.item_rows if r["var"].get()]
        if not urls:
            self._log("✗ 请至少选择一个条目")
            return
        for r in self.item_rows:
            if r["var"].get():
                r["bar"].set(0)
        self.parse_btn.configure(state="disabled")
        self.pause_event.set()
        self._set_action_state("running")
        self._log("开始下载...")
        max_workers = int(self.workers_menu.get())
        threading.Thread(target=self._run_download, args=(urls, max_workers), daemon=True).start()

    def _run_download(self, urls, max_workers):
        try:
            downloader.download_parallel(
                urls,
                self.quality_menu.get(),
                self.output_dir,
                max_workers,
                self._progress_hook,
                pause_event=self.pause_event,
            )
            self.after(0, lambda: self._log("全部下载完成"))
        except Exception as e:
            msg = str(e)
            self.after(0, lambda: self._log(f"✗ 错误: {msg}"))
        finally:
            self.after(0, lambda: self._set_action_state("idle"))
            self.after(0, lambda: self.parse_btn.configure(state="normal"))


def main():
    App().mainloop()


if __name__ == "__main__":
    main()
```

- [ ] **Step 2: 语法检查**

Run: `python -c "import ast; ast.parse(open('app.py', encoding='utf-8').read()); print('syntax ok')"`
Expected: 输出 `syntax ok`

- [ ] **Step 3: 导入检查**

Run: `uv run python -c "import app; print('import ok')"`
Expected: 输出 `import ok`

- [ ] **Step 4: 把 config.json 加入 .gitignore**

修改 `.gitignore`，追加一行：

```
config.json
```

- [ ] **Step 5: 提交**

```bash
git add app.py .gitignore
git commit -m "feat: 进度条归入条目、移除状态栏、暂停切换、配置持久化"
```

---

### Task 4: 最终验证

- [ ] **Step 1: 运行全部测试**

Run: `uv run pytest tests/ -v`
Expected: 全部 PASS

- [ ] **Step 2: 启动应用人工检查**

Run: `uv run python app.py`
Expected: 应用启动，URL 输入框预填上次解析的链接（首次为空），输出目录为上次选择目录或默认 Downloads，无状态栏，下载按钮三态切换正常。
