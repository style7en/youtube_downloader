import os
import shutil
from concurrent.futures import ThreadPoolExecutor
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


def format_duration(seconds):
    if seconds is None:
        return "--:--"
    seconds = int(seconds)
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    if h > 0:
        return f"{h:02d}:{m:02d}:{s:02d}"
    return f"{m:02d}:{s:02d}"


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


def download(urls, quality, output_dir, progress_hook):
    if not urls:
        raise ValueError("没有要下载的条目")
    opts = build_ydl_opts(quality, output_dir, progress_hook)
    with yt_dlp.YoutubeDL(opts) as ydl:
        ydl.download(urls)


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
