QUALITY_PRESETS = {
    "最佳": "bestvideo+bestaudio/best",
    "1080p": "bestvideo[height<=1080]+bestaudio/best[height<=1080]",
    "720p": "bestvideo[height<=720]+bestaudio/best[height<=720]",
    "480p": "bestvideo[height<=480]+bestaudio/best[height<=480]",
    "仅音频 (MP3)": "bestaudio",
}


def build_format(quality: str) -> str:
    return QUALITY_PRESETS[quality]
