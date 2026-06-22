import json
import os

CONFIG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json")


def _defaults():
    return {
        "last_url": "",
        "output_dir": os.path.join(os.path.expanduser("~"), "Downloads"),
        "cookies": None,
        "cookies_file": None,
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
