import hashlib
import json
import os
import platform
import shutil
import sys
import tempfile
from pathlib import Path
from urllib.request import urlopen
from zipfile import BadZipFile, ZipFile


RELEASE_URL = "https://pypi.org/pypi/imageio-ffmpeg/0.6.0/json"
FFMPEG_NAME = "ffmpeg.exe" if sys.platform == "win32" else "ffmpeg"
LOCAL_FFMPEG = Path(__file__).resolve().parent / ".ffmpeg" / FFMPEG_NAME
WHEEL_TAGS = {
    ("darwin", "arm64"): "macosx_11_0_arm64",
    ("darwin", "x86_64"): "macosx_10_9_x86_64",
    ("linux", "aarch64"): "manylinux2014_aarch64",
    ("linux", "x86_64"): "manylinux2014_x86_64",
    ("win32", "amd64"): "win_amd64",
    ("win32", "x86"): "win32",
}


def find_ffmpeg() -> str | None:
    system_ffmpeg = shutil.which(FFMPEG_NAME)
    if system_ffmpeg:
        return system_ffmpeg
    if LOCAL_FFMPEG.is_file() and os.access(LOCAL_FFMPEG, os.X_OK):
        return str(LOCAL_FFMPEG)
    return None


def download_ffmpeg() -> None:
    machine = platform.machine().lower()
    tag = WHEEL_TAGS.get((sys.platform, machine))
    if tag is None:
        raise RuntimeError(f"{sys.platform} / {machine} 暂无自动下载支持，请将 FFmpeg 添加到 PATH。")

    print("正在下载 FFmpeg 到项目的 .ffmpeg 目录…", flush=True)
    with urlopen(RELEASE_URL, timeout=30) as response:
        release = json.load(response)
    wheel = next(item for item in release["urls"] if item["filename"].endswith(f"{tag}.whl"))

    LOCAL_FFMPEG.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=LOCAL_FFMPEG.parent) as directory:
        archive = Path(directory) / "ffmpeg.whl"
        with urlopen(wheel["url"], timeout=30) as response, archive.open("wb") as output:
            shutil.copyfileobj(response, output)
        digest = hashlib.sha256(archive.read_bytes()).hexdigest()
        if digest != wheel["digests"]["sha256"]:
            raise RuntimeError("FFmpeg 下载校验失败，请重试。")

        binary = Path(directory) / FFMPEG_NAME
        with ZipFile(archive) as package:
            member = next(name for name in package.namelist() if name.startswith("imageio_ffmpeg/binaries/ffmpeg-"))
            with package.open(member) as source, binary.open("wb") as output:
                shutil.copyfileobj(source, output)
        binary.chmod(0o755)
        binary.replace(LOCAL_FFMPEG)


def main() -> int:
    if find_ffmpeg() is None:
        try:
            download_ffmpeg()
        except (OSError, RuntimeError, BadZipFile, ValueError, KeyError, StopIteration) as error:
            print(f"FFmpeg 安装失败。{error}", file=sys.stderr)
            return 1
        print(f"FFmpeg 已下载到 {LOCAL_FFMPEG}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
