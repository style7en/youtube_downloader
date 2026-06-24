from downloader import (
    build_format,
    QUALITY_PRESETS,
    is_valid_url,
    has_ffmpeg,
    build_ydl_opts,
    format_duration,
    parse_url,
    download_parallel,
)
from unittest.mock import patch, MagicMock
import pytest
import threading


def test_quality_presets_keys():
    assert set(QUALITY_PRESETS.keys()) == {"最佳", "1080p", "720p", "480p", "仅音频 (MP3)"}


def test_build_format_best():
    assert build_format("最佳") == "bestvideo+bestaudio/best"


def test_build_format_1080():
    assert build_format("1080p") == "bestvideo[height<=1080]+bestaudio/best[height<=1080]"


def test_build_format_audio():
    assert build_format("仅音频 (MP3)") == "bestaudio"


def test_valid_url():
    assert is_valid_url("https://www.youtube.com/watch?v=abc123")
    assert is_valid_url("https://youtu.be/abc123")


def test_invalid_url():
    assert not is_valid_url("not a url")
    assert not is_valid_url("")


def test_has_ffmpeg_returns_bool():
    assert isinstance(has_ffmpeg(), bool)


def test_format_duration_none():
    assert format_duration(None) == "--:--"


def test_format_duration_seconds():
    assert format_duration(45) == "00:45"


def test_format_duration_minutes():
    assert format_duration(125) == "02:05"


def test_format_duration_hours():
    assert format_duration(3661) == "01:01:01"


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


@patch("downloader.yt_dlp.YoutubeDL")
def test_parse_url_with_cookies(mock_ydl):
    instance = MagicMock()
    mock_ydl.return_value.__enter__.return_value = instance
    instance.extract_info.return_value = {"title": "test", "duration": 10, "webpage_url": "https://youtu.be/x"}
    parse_url("https://youtu.be/x", cookies="firefox")
    opts = mock_ydl.call_args[0][0]
    assert opts["cookiesfrombrowser"] == ("firefox",)


def test_build_ydl_opts_video():
    opts = build_ydl_opts("最佳", "/tmp/out", progress_hook=None)
    assert opts["format"] == "bestvideo+bestaudio/best"
    assert opts["noplaylist"] is True
    assert "/tmp/out" in opts["outtmpl"]


def test_build_ydl_opts_overwrites_false():
    opts = build_ydl_opts("最佳", "/tmp/out", progress_hook=None)
    assert opts["overwrites"] is False


def test_build_ydl_opts_audio_has_postprocessor():
    opts = build_ydl_opts("仅音频 (MP3)", "/tmp/out", progress_hook=None)
    assert any(pp.get("key") == "FFmpegExtractAudio" for pp in opts.get("postprocessors", []))
    assert opts["merge_output_format"] == "mp4"


def test_build_ydl_opts_with_cookies():
    opts = build_ydl_opts("最佳", "/tmp/out", progress_hook=None, cookies="chrome")
    assert opts["cookiesfrombrowser"] == ("chrome",)


def test_build_ydl_opts_without_cookies():
    opts = build_ydl_opts("最佳", "/tmp/out", progress_hook=None)
    assert "cookiesfrombrowser" not in opts
    assert "cookiefile" not in opts


@patch("downloader._clean_cookies_file", return_value=r"C:\tmp\clean_cookies.txt")
def test_build_ydl_opts_with_cookies_file(mock_clean):
    opts = build_ydl_opts("最佳", "/tmp/out", progress_hook=None, cookies_file=r"C:\tmp\cookies.txt")
    assert opts["cookiefile"] == r"C:\tmp\clean_cookies.txt"
    assert "cookiesfrombrowser" not in opts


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


@patch("downloader.threading.Thread")
@patch("downloader.yt_dlp.YoutubeDL")
def test_download_parallel_uses_max_workers(mock_ydl, mock_thread):
    instance = MagicMock()
    mock_ydl.return_value.__enter__.return_value = instance
    mock_thread.return_value = MagicMock()
    download_parallel(["https://youtu.be/v1"], "最佳", "/tmp", 4, None)
    assert mock_thread.call_count == 4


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


@patch("downloader.yt_dlp.YoutubeDL")
def test_download_parallel_item_callback_success(mock_ydl):
    """retcode 为 0 时 item_callback 报告成功。"""
    instance = MagicMock()
    instance.download.return_value = 0
    mock_ydl.return_value.__enter__.return_value = instance
    calls = []
    download_parallel(
        ["https://youtu.be/v1"], "最佳", "/tmp", 1, None,
        item_callback=lambda url, ok, err: calls.append((url, ok, err)),
    )
    assert calls == [("https://youtu.be/v1", True, None)]


@patch("downloader.yt_dlp.YoutubeDL")
def test_download_parallel_item_callback_failure(mock_ydl):
    """retcode 非零时 item_callback 报告失败。"""
    instance = MagicMock()
    instance.download.return_value = 1
    mock_ydl.return_value.__enter__.return_value = instance
    calls = []
    download_parallel(
        ["https://youtu.be/v1"], "最佳", "/tmp", 1, None,
        item_callback=lambda url, ok, err: calls.append((url, ok, err)),
    )
    assert len(calls) == 1
    assert calls[0][0] == "https://youtu.be/v1"
    assert calls[0][1] is False
    assert "1" in calls[0][2]
