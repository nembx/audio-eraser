# Samsung Audio Eraser Desktop

A local desktop recreation of the Samsung Video Audio Eraser workflow. It separates an input track into vocals, drums, bass, and other, then mixes the selected vocal and accompaniment levels into a new WAV or video file. The source file is preserved.

## What the APK established

REA examined com.samsung.android.video 7.4.00.6 (APK SHA-256 35f5629bd518a507e47b24b5e185e47589b5a2b8a9b0f9f5bfa7e234356844ba). The player writes state and playback status to Samsung's AudioEraserProvider, then observes GLOBAL_AUDIO_ERASER_STATE_CHANGED. The actual Samsung DSP/provider implementation is not in this APK.

This desktop app recreates the local workflow with Demucs htdemucs. Its four stems are music-source categories, so speech in a video may be imperfectly separated and environmental sounds are not individually classified. That is a design choice based on the available APK evidence, not a claim of Samsung algorithm equivalence.

## Requirements

- Python 3.10 or newer with Tk support
- FFmpeg available on PATH
- Demucs and its PyTorch dependencies, installed from requirements.txt

The first separation downloads the Demucs model weights. Processing runs locally after the model is available.

## Run

macOS or Linux

    uv venv .venv
    uv pip install --python .venv/bin/python -r requirements.txt
    ./run.sh

Windows PowerShell

    uv venv .venv
    uv pip install --python .venv/Scripts/python.exe -r requirements.txt
    .\run.bat

Install FFmpeg separately with a package manager such as Homebrew, winget, or apt, then reopen the terminal so ffmpeg is on PATH.

## Use

1. Open an audio or video file.
2. Choose whether to reduce vocals or reduce accompaniment, or set both sliders.
3. Choose an output directory and optionally export the four separated stems.
4. Start processing. Audio inputs produce WAV output. Video inputs produce MP4 with the original video stream and the processed audio.

## Checks

    python -m unittest discover -s tests -v
