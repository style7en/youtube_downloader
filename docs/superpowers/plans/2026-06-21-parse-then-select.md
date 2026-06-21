# 先解析再选择下载 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 修改 YouTube 下载器，使其先解析 URL、列出条目供用户勾选，再下载选中条目。

**Architecture:** 在 `downloader.py` 新增 `parse_url`、`format_duration` 函数，并把 `download` 改为接受 URL 列表。`app.py` 改为两步流程：解析按钮填充可滚动勾选列表，下载按钮下载勾选条目。

**Tech Stack:** Python, yt-dlp, customtkinter, pytest

---

## File Structure

- `downloader.py` — 修改：新增 `format_duration`、`parse_url`；改 `build_ydl_opts`（去掉 playlist 参数）和 `download`（接受 URL 列表）
- `app.py` — 重写 GUI 为两步流程
- `tests/test_downloader.py` — 更新现有测试，新增解析与格式化测试

---

### Task 1: 时长格式化函数

**Files:**
- Modify: `downloader.py`
- Test: `tests/test_downloader.py`

- [ ] **Step 1: 写失败的测试**

在 `tests/test_downloader.py` 顶部 import 中加入 `format_duration`，并追加测试：

```python
def test_format_duration_none():
    assert format_duration(None) == "--:--"


def test_format_duration_seconds():
    assert format_duration(45) == "00:45"


def test_format_duration_minutes():
    assert format_duration(125) == "02:05"


def test_format_duration_hours():
    assert format_duration(3661) == "01:01:01"
```

- [ ] **Step 2: 运行测试确认失败**

Run: `uv run pytest tests/test_downloader.py -k format_duration -v`
Expected: FAIL（ImportError: cannot import name 'format_duration'）

- [ ] **Step 3: 实现**

在 `downloader.py` 的 `has_ffmpeg` 函数后追加：

```python
def format_duration(seconds):
    if seconds is None:
        return "--:--"
    seconds = int(seconds)
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    if h > 0:
        return f"{h:02d}:{m:02d}:{s:02d}"
    return f"{m:02d}:{s:02d}"
```

- [ ] **Step 4: 运行测试确认通过**

Run: `uv run pytest tests/test_downloader.py -k format_duration -v`
Expected: PASS（4 passed）

- [ ] **Step 5: 提交**

```bash
git add downloader.py tests/test_downloader.py
git commit -m "feat: 添加时长格式化函数"
```

---

### Task 2: 解析 URL 函数

**Files:**
- Modify: `downloader.py`
- Test: `tests/test_downloader.py`

- [ ] **Step 1: 写失败的测试**

在 import 中加入 `parse_url`，追加测试：

```python
@patch("downloader.yt_dlp.YoutubeDL")
def test_parse_url_single_video(mock_ydl):
    instance = MagicMock()
    mock_ydl.return_value.__enter__.return_value = instance
    instance.extract_info.return_value = {
        "title": "单个视频",
        "duration": 100,
        "webpage_url": "https://youtu.be/abc",
    }
    items = parse_url("https://youtu.be/abc")
    assert items == [{"title": "单个视频", "duration": 100, "url": "https://youtu.be/abc"}]


@patch("downloader.yt_dlp.YoutubeDL")
def test_parse_url_playlist(mock_ydl):
    instance = MagicMock()
    mock_ydl.return_value.__enter__.return_value = instance
    instance.extract_info.return_value = {
        "entries": [
            {"title": "第一集", "duration": 60, "url": "https://youtu.be/v1"},
            {"title": "第二集", "duration": 120, "url": "https://youtu.be/v2"},
        ],
    }
    items = parse_url("https://youtube.com/playlist?list=xyz")
    assert len(items) == 2
    assert items[0] == {"title": "第一集", "duration": 60, "url": "https://youtu.be/v1"}
    assert items[1]["title"] == "第二集"


def test_parse_url_invalid_raises():
    with pytest.raises(ValueError):
        parse_url("not a url")
```

- [ ] **Step 2: 运行测试确认失败**

Run: `uv run pytest tests/test_downloader.py -k parse_url -v`
Expected: FAIL（ImportError: cannot import name 'parse_url'）

- [ ] **Step 3: 实现**

在 `downloader.py` 末尾追加。注意 entries 项可能用 `url` 或 `webpage_url` 字段，单视频用 `webpage_url`：

```python
def _entry_url(entry):
    return entry.get("webpage_url") or entry.get("url") or entry.get("id")


def parse_url(url):
    if not is_valid_url(url):
        raise ValueError("无效的 URL")
    opts = {"quiet": True, "extract_flat": "in_playlist", "skip_download": True}
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=False)
    entries = info.get("entries")
    if entries is None:
        entries = [info]
    items = []
    for entry in entries:
        if entry is None:
            continue
        items.append({
            "title": entry.get("title", "未知标题"),
            "duration": entry.get("duration"),
            "url": _entry_url(entry),
        })
    return items
```

- [ ] **Step 4: 运行测试确认通过**

Run: `uv run pytest tests/test_downloader.py -k parse_url -v`
Expected: PASS（3 passed）

- [ ] **Step 5: 提交**

```bash
git add downloader.py tests/test_downloader.py
git commit -m "feat: 添加 URL 解析函数"
```

---

### Task 3: 改 build_ydl_opts 去掉 playlist 参数

**Files:**
- Modify: `downloader.py`
- Test: `tests/test_downloader.py`

- [ ] **Step 1: 改测试为失败状态**

替换 `tests/test_downloader.py` 中 `test_build_ydl_opts_video`、`test_build_ydl_opts_playlist`、`test_build_ydl_opts_audio_has_postprocessor` 三个测试为：

```python
def test_build_ydl_opts_video():
    opts = build_ydl_opts("最佳", "/tmp/out", progress_hook=None)
    assert opts["format"] == "bestvideo+bestaudio/best"
    assert opts["noplaylist"] is True
    assert "/tmp/out" in opts["outtmpl"]


def test_build_ydl_opts_audio_has_postprocessor():
    opts = build_ydl_opts("仅音频 (MP3)", "/tmp/out", progress_hook=None)
    assert any(pp.get("key") == "FFmpegExtractAudio" for pp in opts.get("postprocessors", []))
```

（删除 `test_build_ydl_opts_playlist`，因为不再有 playlist 参数。）

- [ ] **Step 2: 运行测试确认失败**

Run: `uv run pytest tests/test_downloader.py -k build_ydl_opts -v`
Expected: FAIL（TypeError: build_ydl_opts() got an unexpected keyword argument 'progress_hook' 或缺少 playlist 位置参数）

- [ ] **Step 3: 实现**

修改 `downloader.py` 中的 `build_ydl_opts` 函数为：

```python
def build_ydl_opts(quality, output_dir, progress_hook):
    opts = {
        "format": build_format(quality),
        "outtmpl": os.path.join(output_dir, "%(title)s.%(ext)s"),
        "noplaylist": True,
        "ignoreerrors": True,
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
Expected: PASS（2 passed）

- [ ] **Step 5: 提交**

```bash
git add downloader.py tests/test_downloader.py
git commit -m "refactor: build_ydl_opts 去掉 playlist 参数"
```

---

### Task 4: 改 download 接受 URL 列表

**Files:**
- Modify: `downloader.py`
- Test: `tests/test_downloader.py`

- [ ] **Step 1: 改测试为失败状态**

替换 `tests/test_downloader.py` 中 `test_download_invalid_url_raises`、`test_download_calls_ydl` 两个测试为：

```python
def test_download_empty_list_raises():
    with pytest.raises(ValueError):
        download([], "最佳", "/tmp", None)


@patch("downloader.yt_dlp.YoutubeDL")
def test_download_calls_ydl_with_list(mock_ydl):
    instance = MagicMock()
    mock_ydl.return_value.__enter__.return_value = instance
    urls = ["https://youtu.be/v1", "https://youtu.be/v2"]
    download(urls, "最佳", "/tmp", None)
    instance.download.assert_called_once_with(urls)
```

- [ ] **Step 2: 运行测试确认失败**

Run: `uv run pytest tests/test_downloader.py -k download -v`
Expected: FAIL（download 签名仍是旧的，断言或参数不匹配）

- [ ] **Step 3: 实现**

修改 `downloader.py` 中的 `download` 函数为：

```python
def download(urls, quality, output_dir, progress_hook):
    if not urls:
        raise ValueError("没有要下载的条目")
    opts = build_ydl_opts(quality, output_dir, progress_hook)
    with yt_dlp.YoutubeDL(opts) as ydl:
        ydl.download(urls)
```

- [ ] **Step 4: 运行全部测试确认通过**

Run: `uv run pytest tests/test_downloader.py -v`
Expected: PASS（全部通过）

- [ ] **Step 5: 提交**

```bash
git add downloader.py tests/test_downloader.py
git commit -m "refactor: download 接受 URL 列表"
```

---

### Task 5: 重写 GUI 为两步流程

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
        self.geometry("680x640")
        self.output_dir = os.path.join(os.path.expanduser("~"), "Downloads")
        self.item_checks = []
        self._build_ui()
        if not downloader.has_ffmpeg():
            self._log("⚠ 未检测到 ffmpeg：MP3 转换和高质量合并将不可用。")

    def _build_ui(self):
        pad = {"padx": 12, "pady": 6}

        ctk.CTkLabel(self, text="视频 / 播放列表 URL").pack(anchor="w", **pad)
        url_row = ctk.CTkFrame(self)
        url_row.pack(fill="x", **pad)
        self.url_entry = ctk.CTkEntry(url_row, width=520)
        self.url_entry.pack(side="left")
        self.parse_btn = ctk.CTkButton(url_row, text="解析", width=100, command=self._start_parse)
        self.parse_btn.pack(side="right")

        sel_row = ctk.CTkFrame(self)
        sel_row.pack(fill="x", **pad)
        ctk.CTkButton(sel_row, text="全选", width=80, command=self._select_all).pack(side="left", padx=(0, 8))
        ctk.CTkButton(sel_row, text="全不选", width=80, command=self._select_none).pack(side="left")

        self.items_frame = ctk.CTkScrollableFrame(self, width=640, height=240, label_text="条目列表")
        self.items_frame.pack(**pad)

        opt_row = ctk.CTkFrame(self)
        opt_row.pack(fill="x", **pad)
        ctk.CTkLabel(opt_row, text="质量").pack(side="left", padx=(0, 8))
        self.quality_menu = ctk.CTkOptionMenu(opt_row, values=list(downloader.QUALITY_PRESETS.keys()))
        self.quality_menu.pack(side="left")

        folder_row = ctk.CTkFrame(self)
        folder_row.pack(fill="x", **pad)
        self.folder_label = ctk.CTkLabel(folder_row, text=self.output_dir)
        self.folder_label.pack(side="left")
        ctk.CTkButton(folder_row, text="选择文件夹", width=100, command=self._choose_folder).pack(side="right")

        self.download_btn = ctk.CTkButton(self, text="下载选中项", command=self._start_download, state="disabled")
        self.download_btn.pack(**pad)

        self.progress = ctk.CTkProgressBar(self, width=640)
        self.progress.set(0)
        self.progress.pack(**pad)

        self.status = ctk.CTkLabel(self, text="就绪")
        self.status.pack(anchor="w", **pad)

        self.logbox = ctk.CTkTextbox(self, width=640, height=120)
        self.logbox.pack(**pad)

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

    def _progress_hook(self, d):
        if d["status"] == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            done = d.get("downloaded_bytes", 0)
            if total:
                frac = done / total
                self.after(0, lambda: self.progress.set(frac))
            name = os.path.basename(d.get("filename", ""))
            self.after(0, lambda: self._set_status(f"下载中: {name}"))
        elif d["status"] == "finished":
            name = os.path.basename(d.get("filename", ""))
            self.after(0, lambda: self.progress.set(1.0))
            self.after(0, lambda: self._log(f"✓ 完成: {name}"))

    def _start_download(self):
        urls = [item["url"] for var, item in self.item_checks if var.get()]
        if not urls:
            self._set_status("请至少选择一个条目")
            return
        self.download_btn.configure(state="disabled")
        self.parse_btn.configure(state="disabled")
        self.progress.set(0)
        self._set_status("开始下载...")
        threading.Thread(target=self._run_download, args=(urls,), daemon=True).start()

    def _run_download(self, urls):
        try:
            downloader.download(
                urls,
                self.quality_menu.get(),
                self.output_dir,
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
git commit -m "feat: GUI 改为先解析再选择下载"
```

---

### Task 6: 更新 README 与最终验证

**Files:**
- Modify: `README.md`

- [ ] **Step 1: 更新 README 使用说明**

将 `README.md` 中「## 使用」一节替换为：

```markdown
## 使用

1. 在输入框粘贴视频或播放列表 URL
2. 点击「解析」，应用会列出可下载的条目（默认全选）
3. 勾选/取消勾选要下载的条目，可用「全选 / 全不选」按钮
4. 选择质量
5. （可选）选择输出文件夹，默认为 `~/Downloads`
6. 点击「下载选中项」
```

- [ ] **Step 2: 运行全部测试**

Run: `uv run pytest tests/ -v`
Expected: 全部 PASS

- [ ] **Step 3: 提交**

```bash
git add README.md
git commit -m "docs: 更新使用说明为先解析再选择流程"
```
