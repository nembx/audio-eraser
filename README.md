# Samsung Audio Eraser Desktop

Samsung Audio Eraser Desktop 是一款本地桌面音频处理工具，支持对音频和视频中的声音进行分离、调节与重新混合。

- 将输入音轨分离为人声、鼓与打击乐、低音和其他四条音轨。
- 分别调节每条音轨的音量，灵活控制不同声音元素的比例。
- 提供去除人声、仅保留人声和完整混合等快捷预设。
- 将处理后的音频导出为 WAV 文件。
- 将处理后的声音合成回原视频，导出保留原画面的 MP4 文件。
- 可选同时导出四条分离音轨，便于后续编辑和使用。

## 启动

在项目目录运行 `uv sync` 安装 Python 依赖，然后运行 `./run.sh`（macOS、Linux）或 `.\run.bat`（Windows）。日常启动只需运行对应的启动脚本。

Intel Mac 使用 `uv sync --python 3.12` 安装依赖。

## FFmpeg

用 `./run.sh`（macOS、Linux）或 `run.bat`（Windows）启动时，项目会优先使用 PATH 中已有的 FFmpeg。若找不到，启动脚本会下载对应平台的 FFmpeg 到项目内的 `.ffmpeg/`，之后直接复用。

也可以在项目目录运行 `python3 ffmpeg_setup.py`（Windows 用 `py ffmpeg_setup.py`）单独准备 FFmpeg。
