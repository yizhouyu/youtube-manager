"""The music bed must start when its first section starts: with a first track that begins after 0 s, ffmpeg's amix
handed over no leading silence and the whole bed slid earlier by that offset (cuts off the beat, silent ending)."""
import math, os, struct, subprocess, sys, tempfile, unittest, wave

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src.editor import edl as E, render as R


def rms(path, a, b):
    with wave.open(path) as w:
        sr, ch = w.getframerate(), w.getnchannels()
        w.setpos(min(int(a * sr), w.getnframes()))
        raw = w.readframes(int((b - a) * sr))
    x = struct.unpack(f"<{len(raw) // 2}h", raw)
    return math.sqrt(sum(v * v for v in x) / max(1, len(x)))


class MusicBedOffset(unittest.TestCase):
    def bed(self, first_start):
        with tempfile.TemporaryDirectory() as td:
            proj = os.path.join(td, "p")
            edit = E.edit_dir(proj)
            os.makedirs(os.path.join(edit, "music"))
            for n, f in (("a", 440), ("b", 880)):
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"sine=f={f}:d=30",
                                os.path.join(edit, "music", n + ".mp3")], check=True)
            shots = [{"id": f"s{i}", "clip": "", "in": 0, "out": 5, "card": {"text": "x"}} for i in range(6)]
            edl = {"project": proj, "shots": shots, "music": [
                {"file": "music/a.mp3", "start": first_start, "in": 1.0}, {"file": None, "start": "s3", "xf": 0.1},
                {"file": "music/b.mp3", "start": "s4", "in": 1.0, "xf": 0.1}]}
            out = os.path.join(td, "m.wav")
            self.assertTrue(R.music_bed(edl, 30.0, td, out))
            with wave.open(out) as w:
                self.assertAlmostEqual(w.getnframes() / w.getframerate(), 30.0, delta=0.1)
            return [rms(out, a, a + 1) for a in (2, 13, 17, 21, 24)]

    def test_late_first_section(self):
        before, on, gap, back, near_end = self.bed("s1")
        self.assertLess(before, 5)          # nothing before the first section
        self.assertGreater(on, 100)
        self.assertLess(gap, 5)             # the silent section sits where it was asked for (15-20 s)
        self.assertGreater(back, 100)
        self.assertGreater(near_end, 100)

    def test_first_section_at_zero(self):
        before, on, gap, back, near_end = self.bed("s0")
        self.assertGreater(before, 100)
        self.assertLess(gap, 5)
        self.assertGreater(back, 100)


if __name__ == "__main__":
    unittest.main(verbosity=2)
