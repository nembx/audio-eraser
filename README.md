# Samsung Audio Eraser Desktop

A local desktop audio eraser. It separates an input track into vocals, drums, bass, and other, lets you adjust each stem independently, then mixes them into a new WAV or video file. The source file is preserved.

## What the APK established

Static analysis of com.samsung.android.video 7.4.00.6 (APK SHA-256 `35f5629bd518a507e47b24b5e185e47589b5a2b8a9b0f9f5bfa7e234356844ba`) found that the player writes state and playback status through a content provider and listens for an Audio Eraser state broadcast. SoundAlive 16.1.32 analysis found the exported `SAContentProvider`, its handling of `INSTANT_AUDIO_ERASER_STATE` and `INSTANT_AUDIO_ERASER_STATUS`, and broadcasts to SystemUI. The provider authority differs between these two APKs, so the findings describe related client and system status paths rather than a verified single end-to-end interface.

The PC version provides a comparable offline workflow using Demucs `htdemucs`. It automatically selects CUDA, Apple MPS, or CPU when available, mixes the four stems independently, and processes the final mix in chunks to limit memory use on longer files. Demucs stems are music-source categories, so speech in a video may be imperfectly separated and environmental sounds are not individually classified.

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
2. Adjust the vocal, drum, bass, and other stem levels independently, or choose a preset.
3. Choose an output directory and optionally export the four separated stems.
4. Start processing. Audio inputs produce WAV output. Video inputs produce MP4 with the original video stream and the processed audio.

## Checks

    python -m unittest discover -s tests -v
