import struct
import tempfile
import unittest
import wave
from pathlib import Path

from tools import sfx


class SoundRecipeTests(unittest.TestCase):
    def test_renders_all_default_recipes_and_protects_existing_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp)
            args = ["build", "all", "--out", tmp]
            self.assertEqual(sfx.main(args), 0)
            first = {p.name: p.read_bytes() for p in output.glob("*.wav")}
            self.assertEqual(len(first), 7)
            self.assertEqual(sfx.main(args), 2)
            self.assertEqual(sfx.main([*args, "--force"]), 0)
            self.assertEqual(first, {p.name: p.read_bytes() for p in output.glob("*.wav")})
            self.assertEqual(len(set(first.values())), len(first))
            for path in output.glob("*.wav"):
                with wave.open(str(path), "rb") as source:
                    self.assertEqual((source.getnchannels(), source.getsampwidth(), source.getframerate()),
                                     (1, 2, 44100))
                    peak = max(map(abs, struct.unpack(f"<{source.getnframes()}h",
                                                      source.readframes(source.getnframes()))))
                    self.assertTrue(0 < peak <= round(sfx.PCM_MAX * sfx.PEAK))

    def test_sample_layer_checks_provenance_and_uses_offset(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            rate = 8000
            sfx.write_wav(base / "seed.wav", struct.pack("<2h", 2000, 3500), rate, False)
            layer = {"type": "wav", "path": "seed.wav", "at": 0.001}
            with self.assertRaisesRegex(ValueError, "source_url"):
                sfx.render({"layers": [layer]}, rate, base)
            layer.update(source_url="https://example.com/seed.wav", license="CC0")
            pcm = sfx.render({"layers": [layer]}, rate, base)
            self.assertEqual(pcm[:16], bytes(16))
            self.assertNotEqual(pcm[16:], bytes(4))

    def test_rejects_invalid_tone_and_silent_output(self):
        with self.assertRaisesRegex(ValueError, "hz"):
            sfx.render({"layers": [{"type": "tone", "hz": 9000, "duration": 0.1}]}, 8000, Path.cwd())
        with self.assertRaisesRegex(ValueError, "silence"):
            sfx.render({"layers": [{"type": "tone", "hz": 100, "duration": 0.1, "gain": 0}]}, 8000, Path.cwd())


if __name__ == "__main__":
    unittest.main()
