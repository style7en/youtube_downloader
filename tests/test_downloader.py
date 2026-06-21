from downloader import build_format, QUALITY_PRESETS


def test_quality_presets_keys():
    assert set(QUALITY_PRESETS.keys()) == {"最佳", "1080p", "720p", "480p", "仅音频 (MP3)"}


def test_build_format_best():
    assert build_format("最佳") == "bestvideo+bestaudio/best"


def test_build_format_1080():
    assert build_format("1080p") == "bestvideo[height<=1080]+bestaudio/best[height<=1080]"


def test_build_format_audio():
    assert build_format("仅音频 (MP3)") == "bestaudio"
