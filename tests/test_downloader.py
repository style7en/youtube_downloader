from downloader import (
    build_format,
    QUALITY_PRESETS,
    is_valid_url,
    has_ffmpeg,
    build_ydl_opts,
    download,
    format_duration,
    parse_url,
)
from unittest.mock import patch, MagicMock
import pytest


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
    with pytest.raises(ValueError):
        download("bad url", "最佳", "/tmp", False, None)


@patch("downloader.yt_dlp.YoutubeDL")
def test_download_calls_ydl(mock_ydl):
    instance = MagicMock()
    mock_ydl.return_value.__enter__.return_value = instance
    download("https://youtu.be/abc", "最佳", "/tmp", False, None)
    instance.download.assert_called_once()
