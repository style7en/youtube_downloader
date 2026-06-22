import json
from unittest.mock import patch

import config


def test_load_config_missing_file_returns_defaults(tmp_path):
    fake_path = tmp_path / "config.json"
    with patch.object(config, "CONFIG_PATH", str(fake_path)):
        data = config.load_config()
    assert data["last_url"] == ""
    assert data["output_dir"]
    assert data["cookies"] is None
    assert data["cookies_file"] is None


def test_save_then_load_roundtrip(tmp_path):
    fake_path = tmp_path / "config.json"
    with patch.object(config, "CONFIG_PATH", str(fake_path)):
        config.save_config({"last_url": "https://youtu.be/abc", "output_dir": "/tmp/out"})
        data = config.load_config()
    assert data["last_url"] == "https://youtu.be/abc"
    assert data["output_dir"] == "/tmp/out"


def test_load_config_corrupt_json_returns_defaults(tmp_path):
    fake_path = tmp_path / "config.json"
    fake_path.write_text("not valid json{", encoding="utf-8")
    with patch.object(config, "CONFIG_PATH", str(fake_path)):
        data = config.load_config()
    assert data["last_url"] == ""
    assert data["output_dir"]
    assert data["cookies"] is None
