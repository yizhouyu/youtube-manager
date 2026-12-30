"""beats.py on synthetic click tracks: tempo within 1 %, beats within 25 ms, the accent found as the bar start."""
import os, subprocess, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import numpy as np
from src.editor import beats as B


def track(path, bpm, first, meter=4, secs=40, sr=44100, seed=0):
    rng = np.random.default_rng(seed)
    y = 0.004 * rng.standard_normal(int(secs * sr))
    t = np.arange(int(0.12 * sr)) / sr
    p, k, x = 60 / bpm, 0, first
    while x < secs - 0.2:
        f, g = (90, 0.8) if k % meter == 0 else (420, 0.35)
        s = int(x * sr)
        y[s:s + len(t)] += g * np.sin(2 * np.pi * f * t) * np.exp(-t * 30)
        y[s:s + 200] += 0.15 * rng.standard_normal(200)
        x += p
        k += 1
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(sr), "-ac", "1", "-i", "-", path],
                   input=y.astype(np.float32).tobytes(), check=True)
    return np.arange(first, secs - 0.2, p)


with tempfile.TemporaryDirectory() as d:
    for bpm, first, meter in ((108, 0.30, 4), (92, 0.55, 4), (128, 0.10, 4), (84, 0.4, 3)):
        p = os.path.join(d, f"{bpm}.wav")
        true = track(p, bpm, first, meter)
        g = B.analyze(p, meter=meter)
        assert abs(g["bpm"] - bpm) / bpm < 0.01, (bpm, g["bpm"])
        got = np.array(g["beats"])
        err = [np.abs(got - t).min() for t in true[2:-2]]
        assert max(err) < 0.025, (bpm, max(err))
        assert g["confidence"] > 0.5, g["confidence"]
        bar = got[g["bar_phase"]::meter]
        assert np.abs(true[::meter][:, None] - bar[2]).min() < 0.03, (bpm, bar[:4])
    # a fixed grid: nothing detected, `first` starts a bar; the sidecar is reused and survives as manual
    g = B.load(p, bpm=100, first=1.4)
    assert g["manual"] and abs(g["beats"][0] - 0.2) < 1e-6 and g["beats"][g["bar_phase"]] == 1.4, g["beats"][:4]
    assert B.load(p)["bpm"] == 100
print("ok beats")
