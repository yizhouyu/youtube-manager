"""A full-range (phone, yuvj420p) clip and a limited-range clip of the same grey ramp must render to the same
limited-range pixels and tag, as a shot, as a cropped portrait shot and as B-roll.
Run: ./venv/bin/python scripts/test_color_range.py"""
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from src.editor import render  # noqa: E402

with tempfile.TemporaryDirectory() as td:
    src = os.path.join(td, "01 - Unedited")
    os.makedirs(src)
    for name, rng, fmt, size in (("PC", "pc", "yuvj420p", "320x180"), ("TV", "tv", "yuv420p", "320x180"),
                                 ("PCV", "pc", "yuvj420p", "180x320")):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=black:s={size}:d=2:r=30",
                        "-vf", f"format=rgb24,scale=out_range={rng}:out_color_matrix=bt709,format={fmt}",
                        "-color_range", rng, "-colorspace", "bt709", "-c:v", "libx264", os.path.join(src, name + ".MP4")], check=True)
    preset = {"w": 320, "h": 180, "vb": "2M"}
    edl = {"project": td, "source_dir": "01 - Unedited", "grades": {}}

    def probe(shot):
        cache = tempfile.mkdtemp(dir=td)
        v = render.render_segment_video(edl, dict({"id": "s", "in": 0.0, "out": 1.0}, **shot), "30", preset, cache, clean=True)
        raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", "0.5", "-i", v, "-frames:v", "1", "-vf",
                              "extractplanes=y", "-f", "rawvideo", "-"], capture_output=True, check=True).stdout
        tag = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=color_range",
                              "-of", "csv=p=0", v], capture_output=True, text=True).stdout.strip().strip(",")
        return sorted(raw)[len(raw) // 2], tag

    for shot in ({"clip": "TV"}, {"clip": "PC"}, {"clip": "PCV", "fit": {"mode": "crop", "y": 0.5}},
                 {"clip": "TV", "broll": [{"clip": "PC", "in": 0.0, "at": 0.0, "dur": 1.0}]}):
        y, tag = probe(shot)
        assert abs(y - 16) <= 1 and tag != "pc", f"{shot}: black at Y={y}, range {tag}"
print("ok")
