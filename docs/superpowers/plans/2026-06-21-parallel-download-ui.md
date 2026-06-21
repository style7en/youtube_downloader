# 并行下载、跳过重复、UI 宽度自适应 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 为 YouTube 下载器增加并行下载（用户可选并行数）、按文件名跳过已存在文件、UI 宽度自适应及每文件独立进度条。

**Architecture:** `downloader.py` 新增 `download_parallel`（用 ThreadPoolExecutor，每 URL 独立 yt-dlp 实例），并在 `build_ydl_opts` 显式设 `overwrites=False`。`app.py` 改 grid 布局实现宽度自适应，下载区为每个进行中文件动态显示进度条。

**Tech Stack:** Python, yt-dlp, customtkinter, concurrent.futures, pytest

---

## File Structure

- `downloader.py` — 修改：`build_ydl_opts` 加 `overwrites=False`；新增 `download_parallel`
- `app.py` — 修改：grid 布局自适应、并行数下拉框、每文件独立进度条
- `tests/test_downloader.py` — 新增 `download_parallel`、`overwrites` 测试

---

### Task 1: build_ydl_opts 显式跳过已存在文件

**Files:**
- Modify: `downloader.py`
- Test: `tests/test_downloader.py`

- [ ] **Step 1: 写失败的测试**

在 `tests/test_downloader.py` 的 `test_build_ydl_opts_video` 之后追加：

```python
def test_build_ydl_opts_overwrites_false():
    opts = build_ydl_opts("最佳", "/tmp/out", progress_hook=None)
    assert opts["overwrites"] is False
```

- [ ] **Step 2: 运行测试确认失败**

Run: `uv run pytest tests/test_downloader.py::test_build_ydl_opts_overwrites_false -v`
Expected: FAIL（KeyError: 'overwrites'）

- [ ] **Step 3: 实现**

修改 `downloader.py` 中 `build_ydl_opts` 的 opts 字典，加入 `"overwrites": False`：

```python
def build_ydl_opts(quality, output_dir, progress_hook):
    opts = {
        "format": build_format(quality),
        "outtmpl": os.path.join(output_dir, "%(title)s.%(ext)s"),
        "noplaylist": True,
        "ignoreerrors": True,
        "overwrites": False,
    }
    if progress_hook is not None:
        opts["progress_hooks"] = [progress_hook]
    if quality == "仅音频 (MP3)":
        opts["postprocessors"] = [{
            "key": "FFmpegExtractAudio",
            "preferredcodec": "mp3",
            "preferredquality": "192",
        }]
    return opts
```

- [ ] **Step 4: 运行测试确认通过**

Run: `uv run pytest tests/test_downloader.py -k build_ydl_opts -v`
Expected: PASS（全部 build_ydl_opts 测试通过）

- [ ] **Step 5: 提交**

```bash
git add downloader.py tests/test_downloader.py
git commit -m "feat: 显式设置 overwrites=False 跳过已存在文件"
```

---

### Task 2: download_parallel 并行下载函数

**Files:**
- Modify: `downloader.py`
- Test: `tests/test_downloader.py`

- [ ] **Step 1: 写失败的测试**

在 `tests/test_downloader.py` import 区加入 `download_parallel`：

```python
from downloader import (
    build_format,
    QUALITY_PRESETS,
    is_valid_url,
    has_ffmpeg,
    build_ydl_opts,
    download,
    format_duration,
    parse_url,
    download_parallel,
)
```

在文件末尾追加测试：

```python
def test_download_parallel_empty_list_raises():
    with pytest.raises(ValueError):
        download_parallel([], "最佳", "/tmp", 3, None)


@patch("downloader.yt_dlp.YoutubeDL")
def test_download_parallel_downloads_each_url(mock_ydl):
    instance = MagicMock()
    mock_ydl.return_value.__enter__.return_value = instance
    urls = ["https://youtu.be/v1", "https://youtu.be/v2", "https://youtu.be/v3"]
    download_parallel(urls, "最佳", "/tmp", 2, None)
    assert instance.download.call_count == 3
    called_urls = [call.args[0] for call in instance.download.call_args_list]
    assert sorted(called_urls) == [["https://youtu.be/v1"], ["https://youtu.be/v2"], ["https://youtu.be/v3"]]


@patch("downloader.ThreadPoolExecutor")
@patch("downloader.yt_dlp.YoutubeDL")
def test_download_parallel_uses_max_workers(mock_ydl, mock_pool):
    instance = MagicMock()
    mock_ydl.return_value.__enter__.return_value = instance
    mock_pool.return_value.__enter__.return_value = MagicMock()
    download_parallel(["https://youtu.be/v1"], "最佳", "/tmp", 4, None)
    mock_pool.assert_called_once_with(max_workers=4)
```

- [ ] **Step 2: 运行测试确认失败**

Run: `uv run pytest tests/test_downloader.py -k download_parallel -v`
Expected: FAIL（ImportError: cannot import name 'download_parallel'）

- [ ] **Step 3: 实现**

在 `downloader.py` 顶部 import 区加入：

```python
from concurrent.futures import ThreadPoolExecutor
```

在 `download` 函数后追加：

```python
def _download_one(url, quality, output_dir, progress_hook):
    opts = build_ydl_opts(quality, output_dir, progress_hook)
    with yt_dlp.YoutubeDL(opts) as ydl:
        ydl.download([url])


def download_parallel(urls, quality, output_dir, max_workers, progress_hook):
    if not urls:
        raise ValueError("没有要下载的条目")
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = [
            executor.submit(_download_one, url, quality, output_dir, progress_hook)
            for url in urls
        ]
        for future in futures:
            try:
                future.result()
            except Exception:
                pass
```

- [ ] **Step 4: 运行测试确认通过**

Run: `uv run pytest tests/test_downloader.py -k download_parallel -v`
Expected: PASS（3 passed）

注意：`test_download_parallel_uses_max_workers` patch 了 `ThreadPoolExecutor`，因此其 `submit`/`result` 不会真正执行 `_download_one`，仅验证构造参数。`test_download_parallel_downloads_each_url` 未 patch 池，真实线程池会执行 mock 的 YoutubeDL。

- [ ] **Step 5: 运行全部下载逻辑测试确认无回归**

Run: `uv run pytest tests/test_downloader.py -v`
Expected: 全部 PASS

- [ ] **Step 6: 提交**

```bash
git add downloader.py tests/test_downloader.py
git commit -m "feat: 添加并行下载函数 download_parallel"
```

---

### Task 3: UI 宽度自适应 + 并行数 + 每文件进度条

**Files:**
- Modify: `app.py`（整体替换）

- [ ] **Step 1: 替换 app.py 内容**

完整写入以下内容到 `app.py`：

```python
import os
import threading
import customtkinter as ctk
from tkinter import filedialog

import downloader

ctk.set_appearance_mode("system")
ctk.set_default_color_theme("blue")


class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("YouTube 下载器")
        self.geometry("680x680")
        self.minsize(560, 600)
        self.output_dir = os.path.join(os.path.expanduser("~"), "Downloads")
        self.item_checks = []
        self.progress_rows = {}
        self.grid_columnconfigure(0, weight=1)
        self._build_ui()
        if not downloader.has_ffmpeg():
            self._log("⚠ 未检测到 ffmpeg：MP3 转换和高质量合并将不可用。")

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

        self.items_frame = ctk.CTkScrollableFrame(self, height=200, label_text="条目列表")
        self.items_frame.grid(row=row, column=0, sticky="ew", **pad)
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

        self.download_btn = ctk.CTkButton(self, text="下载选中项", command=self._start_download, state="disabled")
        self.download_btn.grid(row=row, column=0, **pad)
        row += 1

        self.progress_frame = ctk.CTkScrollableFrame(self, height=120, label_text="下载进度")
        self.progress_frame.grid(row=row, column=0, sticky="ew", **pad)
        self.progress_frame.grid_columnconfigure(0, weight=1)
        row += 1

        self.status = ctk.CTkLabel(self, text="就绪", anchor="w")
        self.status.grid(row=row, column=0, sticky="ew", **pad)
        row += 1

        self.logbox = ctk.CTkTextbox(self, height=100)
        self.logbox.grid(row=row, column=0, sticky="ew", **pad)

    def _choose_folder(self):
        folder = filedialog.askdirectory(initialdir=self.output_dir)
        if folder:
            self.output_dir = folder
            self.folder_label.configure(text=folder)

    def _log(self, msg):
        self.logbox.insert("end", msg + "\n")
        self.logbox.see("end")

    def _set_status(self, msg):
        self.status.configure(text=msg)

    def _clear_items(self):
        for child in self.items_frame.winfo_children():
            child.destroy()
        self.item_checks = []

    def _populate_items(self, items):
        self._clear_items()
        for item in items:
            var = ctk.BooleanVar(value=True)
            text = f"{item['title']} ({downloader.format_duration(item['duration'])})"
            cb = ctk.CTkCheckBox(self.items_frame, text=text, variable=var)
            cb.pack(anchor="w", pady=2)
            self.item_checks.append((var, item))
        if items:
            self.download_btn.configure(state="normal")

    def _select_all(self):
        for var, _ in self.item_checks:
            var.set(True)

    def _select_none(self):
        for var, _ in self.item_checks:
            var.set(False)

    def _start_parse(self):
        url = self.url_entry.get().strip()
        if not downloader.is_valid_url(url):
            self._set_status("请输入有效的 URL")
            return
        self.parse_btn.configure(state="disabled")
        self.download_btn.configure(state="disabled")
        self._clear_items()
        self._set_status("正在解析...")
        threading.Thread(target=self._run_parse, args=(url,), daemon=True).start()

    def _run_parse(self, url):
        try:
            items = downloader.parse_url(url)
            self.after(0, lambda: self._populate_items(items))
            self.after(0, lambda: self._set_status(f"解析完成，共 {len(items)} 个条目"))
        except Exception as e:
            msg = str(e)
            self.after(0, lambda: self._set_status(f"解析失败: {msg}"))
            self.after(0, lambda: self._log(f"✗ 解析失败: {msg}"))
        finally:
            self.after(0, lambda: self.parse_btn.configure(state="normal"))

    def _clear_progress(self):
        for child in self.progress_frame.winfo_children():
            child.destroy()
        self.progress_rows = {}

    def _get_progress_row(self, name):
        if name not in self.progress_rows:
            label = ctk.CTkLabel(self.progress_frame, text=name, anchor="w")
            label.pack(fill="x", padx=4)
            bar = ctk.CTkProgressBar(self.progress_frame)
            bar.set(0)
            bar.pack(fill="x", padx=4, pady=(0, 6))
            self.progress_rows[name] = bar
        return self.progress_rows[name]

    def _progress_hook(self, d):
        name = os.path.basename(d.get("filename", ""))
        if not name:
            return
        if d["status"] == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            done = d.get("downloaded_bytes", 0)
            frac = (done / total) if total else 0
            self.after(0, lambda: self._get_progress_row(name).set(frac))
            self.after(0, lambda: self._set_status(f"下载中: {name}"))
        elif d["status"] == "finished":
            self.after(0, lambda: self._get_progress_row(name).set(1.0))
            self.after(0, lambda: self._log(f"✓ 完成: {name}"))

    def _start_download(self):
        urls = [item["url"] for var, item in self.item_checks if var.get()]
        if not urls:
            self._set_status("请至少选择一个条目")
            return
        self.download_btn.configure(state="disabled")
        self.parse_btn.configure(state="disabled")
        self._clear_progress()
        self._set_status("开始下载...")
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
            )
            self.after(0, lambda: self._set_status("全部下载完成"))
        except Exception as e:
            msg = str(e)
            self.after(0, lambda: self._set_status(f"错误: {msg}"))
            self.after(0, lambda: self._log(f"✗ 错误: {msg}"))
        finally:
            self.after(0, lambda: self.download_btn.configure(state="normal"))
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

- [ ] **Step 4: 提交**

```bash
git add app.py
git commit -m "feat: UI 宽度自适应、并行数选择、每文件进度条"
```

---

### Task 4: 更新 README 与最终验证

**Files:**
- Modify: `README.md`

- [ ] **Step 1: 更新功能与使用说明**

将 `README.md` 中「## 功能」一节（若存在）相关条目与「## 使用」一节更新，体现并行下载与跳过已存在文件。把「## 使用」一节替换为：

```markdown
## 使用

1. 在输入框粘贴视频或播放列表 URL
2. 点击「解析」，应用会列出可下载的条目（默认全选）
3. 勾选/取消勾选要下载的条目，可用「全选 / 全不选」按钮
4. 选择质量与并行数（同时下载的文件数，1-5，默认 3）
5. （可选）选择输出文件夹，默认为 `~/Downloads`
6. 点击「下载选中项」

下载目录中已存在同名文件时会自动跳过，不重复下载。
```

- [ ] **Step 2: 运行全部测试**

Run: `uv run pytest tests/ -v`
Expected: 全部 PASS

- [ ] **Step 3: 提交**

```bash
git add README.md
git commit -m "docs: 更新说明，加入并行下载与跳过重复"
```
