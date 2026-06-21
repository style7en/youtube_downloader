# YouTube 下载器 实现计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 构建一个基于 Python + CustomTkinter 的桌面 GUI 应用，可下载单个 YouTube 视频或整个播放列表，并支持选择视频质量。

**Architecture:** 核心下载逻辑封装在 `downloader.py`（不含 GUI，可独立测试），GUI 层在 `app.py` 中用 CustomTkinter 实现并在后台线程运行下载。质量预设映射为 yt-dlp 的 format 字符串。

**Tech Stack:** Python, yt-dlp, customtkinter, ffmpeg, pytest

---

## File Structure

- `downloader.py` — 核心逻辑：质量预设映射、URL 校验、ffmpeg 检测、下载执行（进度回调）
- `app.py` — CustomTkinter GUI
- `requirements.txt` — 依赖列表
- `tests/test_downloader.py` — 核心逻辑单元测试

---

### Task 1: 项目骨架与依赖

**Files:**
- Create: `requirements.txt`
- Create: `tests/test_downloader.py`（占位，后续任务填充）

- [ ] **Step 1: 写 requirements.txt**

```
yt-dlp
customtkinter
```

- [ ] **Step 2: 安装依赖**

Run: `pip install -r requirements.txt pytest`
Expected: 安装成功

- [ ] **Step 3: 提交**

```bash
git add requirements.txt
git commit -m "chore: 添加项目依赖"
```

---

### Task 2: 质量预设映射

**Files:**
- Create: `downloader.py`
- Test: `tests/test_downloader.py`

- [ ] **Step 1: 写失败的测试**

```python
from downloader import build_format, QUALITY_PRESETS

def test_quality_presets_keys():
    assert set(QUALITY_PRESETS.keys()) == {"最佳", "1080p", "720p", "480p", "仅音频 (MP3)"}

def test_build_format_best():
    assert build_format("最佳") == "bestvideo+bestaudio/best"

def test_build_format_1080():
    assert build_format("1080p") == "bestvideo[height<=1080]+bestaudio/best[height<=1080]"

def test_build_format_audio():
    assert build_format("仅音频 (MP3)") == "bestaudio"
```

- [ ] **Step 2: 运行测试确认失败**

Run: `pytest tests/test_downloader.py -v`
Expected: FAIL（ModuleNotFoundError 或 ImportError）

- [ ] **Step 3: 实现**

```python
QUALITY_PRESETS = {
    "最佳": "bestvideo+bestaudio/best",
    "1080p": "bestvideo[height<=1080]+bestaudio/best[height<=1080]",
    "720p": "bestvideo[height<=720]+bestaudio/best[height<=720]",
    "480p": "bestvideo[height<=480]+bestaudio/best[height<=480]",
    "仅音频 (MP3)": "bestaudio",
}


def build_format(quality: str) -> str:
    return QUALITY_PRESETS[quality]
```

- [ ] **Step 4: 运行测试确认通过**

Run: `pytest tests/test_downloader.py -v`
Expected: PASS

- [ ] **Step 5: 提交**

```bash
git add downloader.py tests/test_downloader.py
git commit -m "feat: 添加质量预设映射"
```

---

### Task 3: URL 校验与 ffmpeg 检测

**Files:**
- Modify: `downloader.py`
- Test: `tests/test_downloader.py`

- [ ] **Step 1: 写失败的测试**

```python
from downloader import is_valid_url, has_ffmpeg

def test_valid_url():
    assert is_valid_url("https://www.youtube.com/watch?v=abc123")
    assert is_valid_url("https://youtu.be/abc123")

def test_invalid_url():
    assert not is_valid_url("not a url")
    assert not is_valid_url("")

def test_has_ffmpeg_returns_bool():
    assert isinstance(has_ffmpeg(), bool)
```

- [ ] **Step 2: 运行测试确认失败**

Run: `pytest tests/test_downloader.py -v`
Expected: FAIL（ImportError）

- [ ] **Step 3: 实现**

在 `downloader.py` 顶部添加 import，并追加函数：

```python
import shutil
from urllib.parse import urlparse


def is_valid_url(url: str) -> bool:
    if not url:
        return False
    parsed = urlparse(url.strip())
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)


def has_ffmpeg() -> bool:
    return shutil.which("ffmpeg") is not None
```

- [ ] **Step 4: 运行测试确认通过**

Run: `pytest tests/test_downloader.py -v`
Expected: PASS

- [ ] **Step 5: 提交**

```bash
git add downloader.py tests/test_downloader.py
git commit -m "feat: 添加 URL 校验与 ffmpeg 检测"
```

---

### Task 4: 下载执行逻辑

**Files:**
- Modify: `downloader.py`
- Test: `tests/test_downloader.py`

- [ ] **Step 1: 写失败的测试（使用 mock，避免真实下载）**

```python
from unittest.mock import patch, MagicMock
from downloader import build_ydl_opts, download

def test_build_ydl_opts_video():
    opts = build_ydl_opts("最佳", "/tmp/out", playlist=False, progress_hook=None)
    assert opts["format"] == "bestvideo+bestaudio/best"
    assert opts["noplaylist"] is True
    assert "/tmp/out" in opts["outtmpl"]

def test_build_ydl_opts_playlist():
    opts = build_ydl_opts("720p", "/tmp/out", playlist=True, progress_hook=None)
    assert opts["noplaylist"] is False

def test_build_ydl_opts_audio_has_postprocessor():
    opts = build_ydl_opts("仅音频 (MP3)", "/tmp/out", playlist=False, progress_hook=None)
    assert any(pp.get("key") == "FFmpegExtractAudio" for pp in opts.get("postprocessors", []))

def test_download_invalid_url_raises():
    import pytest
    with pytest.raises(ValueError):
        download("bad url", "最佳", "/tmp", False, None)

@patch("downloader.yt_dlp.YoutubeDL")
def test_download_calls_ydl(mock_ydl):
    instance = MagicMock()
    mock_ydl.return_value.__enter__.return_value = instance
    download("https://youtu.be/abc", "最佳", "/tmp", False, None)
    instance.download.assert_called_once()
```

- [ ] **Step 2: 运行测试确认失败**

Run: `pytest tests/test_downloader.py -v`
Expected: FAIL（ImportError / AttributeError）

- [ ] **Step 3: 实现**

在 `downloader.py` 顶部添加 `import os` 和 `import yt_dlp`，并追加：

```python
def build_ydl_opts(quality, output_dir, playlist, progress_hook):
    opts = {
        "format": build_format(quality),
        "outtmpl": os.path.join(output_dir, "%(title)s.%(ext)s"),
        "noplaylist": not playlist,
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


def download(url, quality, output_dir, playlist, progress_hook):
    if not is_valid_url(url):
        raise ValueError("无效的 URL")
    opts = build_ydl_opts(quality, output_dir, playlist, progress_hook)
    with yt_dlp.YoutubeDL(opts) as ydl:
        ydl.download([url])
```

- [ ] **Step 4: 运行测试确认通过**

Run: `pytest tests/test_downloader.py -v`
Expected: PASS

- [ ] **Step 5: 提交**

```bash
git add downloader.py tests/test_downloader.py
git commit -m "feat: 添加下载执行逻辑"
```

---

### Task 5: GUI 界面

**Files:**
- Create: `app.py`

- [ ] **Step 1: 实现 GUI**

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
        self.geometry("640x520")
        self.output_dir = os.path.join(os.path.expanduser("~"), "Downloads")
        self._build_ui()
        if not downloader.has_ffmpeg():
            self._log("⚠ 未检测到 ffmpeg：MP3 转换和高质量合并将不可用。")

    def _build_ui(self):
        pad = {"padx": 12, "pady": 6}

        ctk.CTkLabel(self, text="视频 / 播放列表 URL").pack(anchor="w", **pad)
        self.url_entry = ctk.CTkEntry(self, width=600)
        self.url_entry.pack(**pad)

        row = ctk.CTkFrame(self)
        row.pack(fill="x", **pad)
        ctk.CTkLabel(row, text="质量").pack(side="left", padx=(0, 8))
        self.quality_menu = ctk.CTkOptionMenu(row, values=list(downloader.QUALITY_PRESETS.keys()))
        self.quality_menu.pack(side="left")
        self.playlist_var = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(row, text="下载播放列表", variable=self.playlist_var).pack(side="left", padx=16)

        folder_row = ctk.CTkFrame(self)
        folder_row.pack(fill="x", **pad)
        self.folder_label = ctk.CTkLabel(folder_row, text=self.output_dir)
        self.folder_label.pack(side="left")
        ctk.CTkButton(folder_row, text="选择文件夹", width=100, command=self._choose_folder).pack(side="right")

        self.download_btn = ctk.CTkButton(self, text="下载", command=self._start_download)
        self.download_btn.pack(**pad)

        self.progress = ctk.CTkProgressBar(self, width=600)
        self.progress.set(0)
        self.progress.pack(**pad)

        self.status = ctk.CTkLabel(self, text="就绪")
        self.status.pack(anchor="w", **pad)

        self.logbox = ctk.CTkTextbox(self, width=600, height=180)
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
        url = self.url_entry.get().strip()
        if not downloader.is_valid_url(url):
            self._set_status("请输入有效的 URL")
            return
        self.download_btn.configure(state="disabled")
        self.progress.set(0)
        self._set_status("开始下载...")
        thread = threading.Thread(target=self._run_download, args=(url,), daemon=True)
        thread.start()

    def _run_download(self, url):
        try:
            downloader.download(
                url,
                self.quality_menu.get(),
                self.output_dir,
                self.playlist_var.get(),
                self._progress_hook,
            )
            self.after(0, lambda: self._set_status("全部下载完成"))
        except Exception as e:
            msg = str(e)
            self.after(0, lambda: self._set_status(f"错误: {msg}"))
            self.after(0, lambda: self._log(f"✗ 错误: {msg}"))
        finally:
            self.after(0, lambda: self.download_btn.configure(state="normal"))


if __name__ == "__main__":
    App().mainloop()
```

- [ ] **Step 2: 语法检查**

Run: `python -c "import ast; ast.parse(open('app.py', encoding='utf-8').read())"`
Expected: 无输出（语法正确）

- [ ] **Step 3: 提交**

```bash
git add app.py
git commit -m "feat: 添加 CustomTkinter GUI"
```

---

### Task 6: 说明文档与最终验证

**Files:**
- Create: `README.md`

- [ ] **Step 1: 写 README**

包含：项目简介、依赖安装（pip + ffmpeg）、运行方式 `python app.py`、功能说明。

- [ ] **Step 2: 运行全部测试**

Run: `pytest tests/ -v`
Expected: 全部 PASS

- [ ] **Step 3: 提交**

```bash
git add README.md
git commit -m "docs: 添加 README"
```
