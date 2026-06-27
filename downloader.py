import os
import queue
import shutil
import tempfile
import threading
from urllib.parse import urlparse

import yt_dlp

QUALITY_PRESETS = {
    "最佳": "bestvideo+bestaudio/best",
    "1080p": "bestvideo[height<=1080]+bestaudio/best[height<=1080]",
    "720p": "bestvideo[height<=720]+bestaudio/best[height<=720]",
    "480p": "bestvideo[height<=480]+bestaudio/best[height<=480]",
    "仅音频 (MP3)": "bestaudio",
}


def build_format(quality: str) -> str:
    return QUALITY_PRESETS[quality]


def is_valid_url(url: str) -> bool:
    if not url:
        return False
    parsed = urlparse(url.strip())
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)


def has_ffmpeg() -> bool:
    return shutil.which("ffmpeg") is not None


def has_node() -> bool:
    return shutil.which("node") is not None


def format_duration(seconds):
    if seconds is None:
        return "--:--"
    seconds = int(seconds)
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    if h > 0:
        return f"{h:02d}:{m:02d}:{s:02d}"
    return f"{m:02d}:{s:02d}"


def _clean_cookies_file(source_path):
    """读取 cookies.txt，只保留 youtube.com 相关行，修复格式后写入临时文件并返回路径。"""
    temp = tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", delete=False, suffix=".txt")
    kept = False
    with open(source_path, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                temp.write(line)
                continue
            parts = stripped.split("\t")
            if len(parts) < 2:
                continue
            domain = parts[0]
            if ".youtube.com" not in domain and domain != "youtube.com":
                continue
            # 修复 domain_specified 字段：domain 以 . 开头则应为 TRUE，否则为 FALSE
            parts[1] = "TRUE" if domain.startswith(".") else "FALSE"
            temp.write("\t".join(parts) + "\n")
            kept = True
    temp.close()
    if not kept:
        os.unlink(temp.name)
        raise ValueError("cookies.txt 中未找到 youtube.com 相关的 cookie，请确认已登录 YouTube 后重新导出。")
    return temp.name


def _entry_url(entry):
    return entry.get("webpage_url") or entry.get("url") or entry.get("id")


def build_ydl_opts(quality, output_dir, progress_hook, cookies=None, cookies_file=None):
    opts = {
        "format": build_format(quality),
        "outtmpl": os.path.join(output_dir, "%(title)s.%(ext)s"),
        "noplaylist": True,
        "ignoreerrors": False,
        "overwrites": False,
        "retries": 10,
        "fragment_retries": 10,
        "file_access_retries": 3,
        "merge_output_format": "mp4",
        "format_sort": ["vcodec:h264", "acodec:aac", "res", "fps"],
    }
    if cookies_file is not None:
        opts["cookiefile"] = _clean_cookies_file(cookies_file)
    elif cookies is not None:
        opts["cookiesfrombrowser"] = (cookies,)
    if has_node():
        opts["js_runtimes"] = {"node": {}}
    if progress_hook is not None:
        opts["progress_hooks"] = [progress_hook]
    if quality == "仅音频 (MP3)":
        opts["postprocessors"] = [{
            "key": "FFmpegExtractAudio",
            "preferredcodec": "mp3",
            "preferredquality": "192",
        }]
    return opts


def parse_url(url, cookies=None, cookies_file=None):
    if not is_valid_url(url):
        raise ValueError("无效的 URL")
    opts = {"quiet": True, "extract_flat": "in_playlist", "skip_download": True}
    if has_node():
        opts["js_runtimes"] = {"node": {}}
    if cookies_file is not None:
        opts["cookiefile"] = _clean_cookies_file(cookies_file)
    elif cookies is not None:
        opts["cookiesfrombrowser"] = (cookies,)
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=False)
    entries = info.get("entries")
    if entries is None:
        entries = [info]
    items = []
    for entry in entries:
        if entry is None:
            continue
        title = entry.get("title")
        if title is None:
            continue
        items.append({
            "title": title,
            "duration": entry.get("duration"),
            "url": _entry_url(entry),
        })
    return items


def _download_one(url, quality, output_dir, progress_hook, cookies, cookies_file, logger=None):
    opts = build_ydl_opts(quality, output_dir, progress_hook, cookies=cookies, cookies_file=cookies_file)
    if logger is not None:
        opts["logger"] = logger
    with yt_dlp.YoutubeDL(opts) as ydl:
        retcode = ydl.download([url])
        if retcode != 0:
            raise RuntimeError(f"yt-dlp 返回错误码 {retcode}")


def download_parallel(urls, quality, output_dir, max_workers, progress_hook, pause_event=None,
                      cookies=None, cookies_file=None, item_callback=None, logger=None):
    """并行下载 URL 列表。

    item_callback(url, ok, error): 每个条目完成时回调，ok 为 bool，error 为失败时的异常消息。
    logger: yt-dlp 的 logger 对象（提供 debug/info/warning/error 方法）。
    """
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
            error = None
            try:
                _download_one(url, quality, output_dir, progress_hook, cookies, cookies_file, logger=logger)
            except Exception as e:
                error = str(e) or e.__class__.__name__
            finally:
                if item_callback is not None:
                    item_callback(url, error is None, error)
                task_queue.task_done()

    threads = [threading.Thread(target=worker, daemon=True) for _ in range(max_workers)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
