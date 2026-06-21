# YouTube 下载器

一个基于 Python + CustomTkinter 的桌面 GUI 应用，用于从 YouTube 下载视频。

## 功能

- 解析链接后列出条目，手动勾选要下载的内容（单视频和播放列表均支持）
- 选择视频质量：最佳 / 1080p / 720p / 480p / 仅音频 (MP3)
- 并行下载多个条目，并行数可选（1-5）
- 自动跳过下载目录中已存在的同名文件
- 每个文件独立进度条与日志

## 依赖安装

```bash
pip install -r requirements.txt
```

此外需要安装 [ffmpeg](https://ffmpeg.org/) 并加入系统 PATH，用于高质量视频+音频合并和 MP3 转换。若未安装，应用仍可运行，但相关功能不可用（启动时会提示）。

- Windows: `winget install ffmpeg` 或从官网下载
- macOS: `brew install ffmpeg`
- Linux: `sudo apt install ffmpeg`

## 运行

```bash
python app.py
```

## 使用

1. 在输入框粘贴视频或播放列表 URL
2. 点击「解析」，应用会列出可下载的条目（默认全选）
3. 勾选/取消勾选要下载的条目，可用「全选 / 全不选」按钮
4. 选择质量与并行数（同时下载的文件数，1-5，默认 3）
5. （可选）选择输出文件夹，默认为 `~/Downloads`
6. 点击「下载选中项」

下载目录中已存在同名文件时会自动跳过，不重复下载。

## 测试

```bash
pytest tests/ -v
```

## 项目结构

- `downloader.py` — 核心下载逻辑（质量映射、URL 校验、解析链接、ffmpeg 检测、下载执行）
- `app.py` — CustomTkinter 图形界面
- `tests/test_downloader.py` — 核心逻辑单元测试
