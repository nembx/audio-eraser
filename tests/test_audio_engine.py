import tempfile
import unittest
import wave
from pathlib import Path

import numpy as np

from audio_engine import _output_paths, mix_stems


class MixStemsTests(unittest.TestCase):
    def _write_stem(self, path: Path, samples: list[int]) -> None:
        with wave.open(str(path), "wb") as writer:
            writer.setnchannels(1)
            writer.setsampwidth(2)
            writer.setframerate(44100)
            writer.writeframes(np.asarray(samples, dtype="<i2").tobytes())

    def _make_stems(self, root: Path) -> list[Path]:
        stems = [root / f"{name}.wav" for name in ("vocals", "drums", "bass", "other")]
        for path, value in zip(stems, (1200, 800, 600, 400)):
            self._write_stem(path, [value, -value])
        return stems

    def test_can_keep_only_vocals(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            stems = self._make_stems(root)
            output = root / "mixed.wav"
            mix_stems(stems, output, 1.0, 0.0)
            with wave.open(str(output), "rb") as reader:
                result = np.frombuffer(reader.readframes(reader.getnframes()), dtype="<i2")
            self.assertEqual(result.tolist(), [1200, -1200])

    def test_can_keep_only_accompaniment(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            stems = self._make_stems(root)
            output = root / "mixed.wav"
            mix_stems(stems, output, 0.0, 1.0)
            with wave.open(str(output), "rb") as reader:
                result = np.frombuffer(reader.readframes(reader.getnframes()), dtype="<i2")
            self.assertEqual(result.tolist(), [1800, -1800])

    def test_can_attenuate_each_stem_independently(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            stems = self._make_stems(root)
            output = root / "mixed.wav"
            mix_stems(stems, output, 1.0, 1.0, (0.0, 0.5, 0.0, 0.25))
            with wave.open(str(output), "rb") as reader:
                result = np.frombuffer(reader.readframes(reader.getnframes()), dtype="<i2")
            self.assertEqual(result.tolist(), [500, -500])

    def test_rejects_invalid_stem_levels(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            stems = self._make_stems(root)
            with self.assertRaises(ValueError):
                mix_stems(stems, root / "mixed.wav", 1.0, 1.0, (1.0, -0.1, 1.0, 1.0))

    def test_mix_clips_to_pcm_bounds(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            stems = [root / f"{name}.wav" for name in ("vocals", "drums", "bass", "other")]
            for path in stems:
                self._write_stem(path, [20000, -20000])
            output = root / "mixed.wav"
            mix_stems(stems, output, 1.0, 1.0)
            with wave.open(str(output), "rb") as reader:
                result = np.frombuffer(reader.readframes(reader.getnframes()), dtype="<i2")
            self.assertEqual(result.tolist(), [32767, -32768])

    def test_mix_streams_across_chunk_boundary(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            sample_count = 65536 + 7
            stems = [root / f"{name}.wav" for name in ("vocals", "drums", "bass", "other")]
            for path, value in zip(stems, (1200, 800, 600, 400)):
                self._write_stem(path, [value] * sample_count)

            output = root / "mixed.wav"
            mix_stems(stems, output, 0.5, 0.25)

            with wave.open(str(output), "rb") as reader:
                frame_count = reader.getnframes()
                result = np.frombuffer(reader.readframes(frame_count), dtype="<i2")
            self.assertEqual(frame_count, sample_count)
            self.assertEqual(result[0], 1050)
            self.assertEqual(result[-1], 1050)

    def test_output_names_preserve_existing_results(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "clip.mp4"
            (root / "clip_audio_eraser.mp4").touch()
            (root / "clip_stems_2").mkdir()
            output, stems = _output_paths(source, root, True)
            self.assertEqual(output.name, "clip_audio_eraser_3.mp4")
            self.assertEqual(stems.name, "clip_stems_3")


if __name__ == "__main__":
    unittest.main()
