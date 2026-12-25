from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import wave
from contextlib import ExitStack
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import numpy as np

from ffmpeg_setup import find_ffmpeg


VIDEO_EXTENSIONS = {".3gp", ".avi", ".m4v", ".mkv", ".mov", ".mp4", ".webm", ".wmv"}
STEM_NAMES = ("vocals", "drums", "bass", "other")
DEFAULT_STEM_LEVELS = (0.25, 1.0, 1.0, 1.0)
FFMPEG_MISSING = "找不到 FFmpeg，请运行 ffmpeg_setup.py 下载。"


@dataclass(frozen=True)
class ProcessResult:
    output_path: Path
    stems_directory: Path | None


def check_dependencies() -> list[str]:
    problems: list[str] = []
    if find_ffmpeg() is None:
        problems.append(FFMPEG_MISSING)
    try:
        import demucs  # noqa: F401
    except ImportError:
        problems.append("Demucs is not installed in this Python environment.")
    return problems


def _processing_device() -> str:
    import torch

    if torch.cuda.is_available():
        return "cuda"
    mps = getattr(torch.backends, "mps", None)
    if mps is not None and mps.is_available():
        return "mps"
    return "cpu"


def _run(command: list[str], status: Callable[[str], None]) -> None:
    process = subprocess.Popen(
        command,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    assert process.stdout is not None
    recent_output: list[str] = []
    for line in process.stdout:
        line = line.strip()
        if line:
            status(line)
            recent_output.append(line)
            recent_output = recent_output[-8:]
    result = process.wait()
    if result != 0:
        details = "\n".join(recent_output)
        raise RuntimeError(f"Command failed with exit code {result}: {' '.join(command[:3])}\n{details}")


def mix_stems(
    stem_paths: list[Path],
    destination: Path,
    vocals_level: float,
    accompaniment_level: float,
    stem_levels: tuple[float, float, float, float] | None = None,
) -> None:
    if len(stem_paths) != len(STEM_NAMES):
        raise ValueError("Expected vocals, drums, bass, and other stems.")
    levels = (
        stem_levels
        if stem_levels is not None
        else (vocals_level, accompaniment_level, accompaniment_level, accompaniment_level)
    )
    if len(levels) != len(STEM_NAMES) or any(not 0.0 <= level <= 1.0 for level in levels):
        raise ValueError("Each stem level must be between 0 and 1.")

    with ExitStack() as stack:
        readers = [stack.enter_context(wave.open(str(path), "rb")) for path in stem_paths]
        parameters = readers[0].getparams()
        if parameters.sampwidth != 2:
            raise ValueError("The separator returned audio that is not 16-bit PCM.")

        expected_format = (
            parameters.nchannels, parameters.sampwidth, parameters.framerate, parameters.nframes
        )
        for reader in readers[1:]:
            current = reader.getparams()
            current_format = (current.nchannels, current.sampwidth, current.framerate, current.nframes)
            if current_format != expected_format:
                raise ValueError("Separated stems have incompatible audio formats.")

        chunk_frames = 65536
        with wave.open(str(destination), "wb") as writer:
            writer.setnchannels(parameters.nchannels)
            writer.setsampwidth(parameters.sampwidth)
            writer.setframerate(parameters.framerate)

            while True:
                chunks = [reader.readframes(chunk_frames) for reader in readers]
                if not chunks[0]:
                    break
                if any(len(chunk) != len(chunks[0]) for chunk in chunks[1:]):
                    raise ValueError("Separated stems ended at different sample positions.")

                samples = [np.frombuffer(chunk, dtype="<i2").astype(np.float32) for chunk in chunks]
                mixed = sum(sample * level for sample, level in zip(samples, levels))
                pcm = np.clip(np.rint(mixed), -32768, 32767).astype("<i2")
                writer.writeframesraw(pcm.tobytes())


def _output_paths(source: Path, output_directory: Path, is_video: bool) -> tuple[Path, Path]:
    extension = ".mp4" if is_video else ".wav"
    suffix = ""
    index = 2
    while True:
        output_path = output_directory / f"{source.stem}_audio_eraser{suffix}{extension}"
        stems_directory = output_directory / f"{source.stem}_stems{suffix}"
        if not output_path.exists() and not stems_directory.exists():
            return output_path, stems_directory
        suffix = f"_{index}"
        index += 1


def process_media(
    source: Path,
    output_directory: Path,
    vocals_level: float,
    accompaniment_level: float,
    export_stems: bool,
    status: Callable[[str], None],
    stem_levels: tuple[float, float, float, float] | None = None,
) -> ProcessResult:
    source = source.expanduser().resolve()
    output_directory = output_directory.expanduser().resolve()
    if not source.is_file():
        raise FileNotFoundError(f"Input file not found: {source}")
    ffmpeg = find_ffmpeg()
    if ffmpeg is None:
        raise RuntimeError(FFMPEG_MISSING)
    output_directory.mkdir(parents=True, exist_ok=True)
    is_video = source.suffix.lower() in VIDEO_EXTENSIONS
    output_path, selected_stems_directory = _output_paths(source, output_directory, is_video)
    partial_output = output_path.with_name(output_path.stem + ".partial" + output_path.suffix)

    with tempfile.TemporaryDirectory(prefix="samsung-audio-eraser-") as temporary_name:
        temporary = Path(temporary_name)
        extracted_audio = temporary / "source.wav"
        status("正在读取音频")
        _run(
            [
                ffmpeg, "-y", "-i", str(source), "-vn", "-ac", "2", "-ar", "44100",
                "-c:a", "pcm_" + "s16le", str(extracted_audio),
            ],
            status,
        )

        separated_root = temporary / "separated"
        device = _processing_device()
        status(f"正在分离音轨类别（{device}），这一步可能需要一些时间")
        _run(
            [
                sys.executable, "-m", "demucs.separate", "--device", device, "-n", "htdemucs",
                "--out", str(separated_root), str(extracted_audio),
            ],
            status,
        )
        stem_directory = separated_root / "htdemucs" / extracted_audio.stem
        stems = [stem_directory / f"{name}.wav" for name in STEM_NAMES]
        missing = [path.name for path in stems if not path.is_file()]
        if missing:
            raise RuntimeError(f"Demucs did not create expected stems: {', '.join(missing)}")

        mixed_audio = temporary / "processed.wav"
        status("正在合成人声与伴奏")
        mix_stems(stems, mixed_audio, vocals_level, accompaniment_level, stem_levels)

        status("正在写入结果")
        if is_video:
            _run(
                [
                    ffmpeg, "-y", "-i", str(source), "-i", str(mixed_audio), "-map", "0:v:0",
                    "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                    "-shortest", str(partial_output),
                ],
                status,
            )
        else:
            shutil.copy2(mixed_audio, partial_output)

        partial_output.replace(output_path)
        stems_directory: Path | None = None
        if export_stems:
            stems_directory = selected_stems_directory
            stems_directory.mkdir(parents=True, exist_ok=True)
            for path in stems:
                shutil.copy2(path, stems_directory / path.name)

    return ProcessResult(output_path=output_path, stems_directory=stems_directory)
