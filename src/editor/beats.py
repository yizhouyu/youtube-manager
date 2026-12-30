"""Beat grid of a music file: tempo, beat times, bar starts. numpy/scipy only (no librosa in the venv).

    python -m src.editor.beats track.mp3                    # print tempo / confidence / first beats
    python -m src.editor.beats track.mp3 --out x.beats.json
    python -m src.editor.beats track.mp3 --bpm 92           # the tempo is known: only track the phase
    python -m src.editor.beats track.mp3 --bpm 92 --first 0.41   # fixed grid, nothing is detected
    python -m src.editor.beats track.mp3 --click out.wav    # the track with a click on every beat (check by ear)

Method: log-compressed spectral flux in ~40 mel-like bands (10 ms hop) -> autocorrelation tempo with a
log-normal prior around 110 BPM -> dynamic-programming beat tracking (Ellis 2007) -> bar phase from the
low-band energy and flux on every 4th (or 3rd) beat.

`confidence` = how much stronger the onsets are on the beats than halfway between them (0..1). Under ~0.25
(drumless piano, rubato) don't trust the grid: pass --bpm/--first by hand or cut to phrases by ear.
`load(path)` caches the result next to the track as `<file>.beats.json` (re-made when the track or VERSION changes).
"""
import argparse
import json
import os
import subprocess

import numpy as np

SR = 22050
HOP = 220            # ~10 ms
NFFT = 1024
FPS = SR / HOP
VERSION = 1


def decode(path, sr=SR):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vn", "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32)


def onset_envelope(y):
    """-> (flux, low): positive change of the log band energies per 10 ms frame, all bands / below ~200 Hz.
    Frame i is centred on sample i * HOP."""
    y = np.concatenate([np.zeros(NFFT // 2, np.float32), y, np.zeros(NFFT, np.float32)])
    n = 1 + (len(y) - NFFT) // HOP
    win = np.hanning(NFFT).astype(np.float32)
    freqs = np.fft.rfftfreq(NFFT, 1 / SR)
    mel = lambda f: 2595 * np.log10(1 + f / 700)
    edges = np.linspace(mel(30), mel(9000), 41)
    band = np.clip(np.digitize(mel(freqs), edges) - 1, -1, 40)
    bands = [np.where(band == b)[0] for b in range(40)]
    bands = [b for b in bands if len(b)]
    E = np.empty((n, len(bands)), np.float32)
    for s in range(0, n, 2000):          # in blocks: a 4-minute track stays small in memory
        idx = np.arange(s, min(n, s + 2000))
        fr = y[idx[:, None] * HOP + np.arange(NFFT)[None, :]] * win
        P = np.abs(np.fft.rfft(fr, axis=1)) ** 2
        E[idx] = np.stack([P[:, b].sum(1) for b in bands], 1)
    L = np.log1p(E / (E.mean() + 1e-12) * 100)
    d = np.zeros_like(L)
    d[2:] = np.maximum(0, L[2:] - L[:-2])
    lows = [i for i, b in enumerate(bands) if freqs[b].mean() < 200]
    return _norm(d.mean(1)), _norm(d[:, lows].mean(1) if lows else d.mean(1))


def _norm(x):
    k = int(FPS) * 2 + 1                  # remove the slow level (2 s), keep the peaks
    pad = np.pad(x, k // 2, mode="edge")
    x = np.maximum(0, x - np.convolve(pad, np.ones(k) / k, "valid"))
    return x / (x.std() + 1e-9)


def tempo(env, lo=60.0, hi=180.0, prior=110.0):
    """Best BPM from the autocorrelation of the onset envelope (parabolic peak)."""
    e = env - env.mean()
    n = 1 << (2 * len(e) - 1).bit_length()
    F = np.fft.rfft(e, n)
    ac = np.fft.irfft(F * np.conj(F), n)[:int(FPS * 60 / lo * 2) + 3]
    ac = ac / (ac[0] + 1e-9)
    lags = np.arange(int(FPS * 60 / hi), int(FPS * 60 / lo) + 1)
    lags = lags[2 * lags + 1 < len(ac)]
    score = (ac[lags] + 0.5 * np.maximum(ac[2 * lags], ac[2 * lags + 1])) * \
        np.exp(-0.5 * (np.log2(60 * FPS / lags / prior) / 0.7) ** 2)
    k = int(np.argmax(score))
    p = float(lags[k])
    if 0 < k < len(lags) - 1:
        a, b, c = score[k - 1], score[k], score[k + 1]
        if a - 2 * b + c < 0:
            p += 0.5 * (a - c) / (a - 2 * b + c)
    return 60 * FPS / p


def track(env, bpm, tight=100.0):
    """Dynamic-programming beat tracking around a tempo -> beat times in seconds."""
    per = 60 * FPS / bpm
    g = np.exp(-0.5 * (np.arange(-int(per), int(per) + 1) * 32 / per) ** 2)
    loc = np.convolve(env, g, "same")
    back = np.arange(-int(round(2 * per)), -int(round(per / 2)) + 1)
    cost = -tight * np.log(-back / per) ** 2
    cum, prev = loc.copy(), np.full(len(loc), -1)
    started = False
    for i in range(len(loc)):
        j = i + back
        ok = j >= 0
        if ok.any():
            v = cum[j[ok]] + cost[ok]
            b = int(np.argmax(v))
            cum[i] = loc[i] + v[b]
            prev[i] = j[ok][b]
        if not started and loc[i] < 0.01 * loc.max():
            prev[i] = -1
        else:
            started = True
    tail = np.arange(max(0, len(cum) - int(2 * per)), len(cum))
    i = int(tail[np.argmax(cum[tail])])
    out = []
    while i >= 0:
        out.append(i)
        i = int(prev[i])
    out = np.array(out[::-1], float)
    # snap each beat to the onset peak within 30 ms: the DP may sit a frame or two beside it
    for k, b in enumerate(out):
        a, z = max(0, int(b) - 3), min(len(env), int(b) + 4)
        if env[a:z].max() > 1.0:
            out[k] = a + int(np.argmax(env[a:z]))
    return out / FPS


def bars(env, low, beats, meter=4):
    """Index (0..meter-1) of the first beat that starts a bar: the phase with the strongest low-end hits."""
    idx = np.clip((beats * FPS).round().astype(int), 0, len(env) - 1)
    hit = np.array([low[max(0, i - 3):i + 4].max() + 0.5 * env[max(0, i - 3):i + 4].max() for i in idx])
    return int(np.argmax([hit[p::meter].mean() if len(hit[p::meter]) else 0 for p in range(meter)]))


def confidence(env, beats):
    if len(beats) < 4:
        return 0.0
    at = lambda t: np.mean([env[max(0, int(x * FPS) - 3):int(x * FPS) + 4].max() for x in t if int(x * FPS) + 4 < len(env)])
    on, off = at(beats[:-1]), at((beats[:-1] + beats[1:]) / 2)
    return float(max(0.0, (on - off) / (on + off + 1e-9)))


def analyze(path, bpm=None, first=None, meter=4):
    y = decode(path)
    dur = len(y) / SR
    env, low = onset_envelope(y)
    if bpm and first is not None:
        p = 60.0 / bpm
        beats = np.arange(first % p, dur, p)
        phase = int(round((first - beats[0]) / p)) % meter
    else:
        beats = track(env, bpm or tempo(env))
        phase = bars(env, low, beats, meter)
    med = float(np.median(np.diff(beats))) if len(beats) > 1 else 0.0
    idx = np.clip((beats * FPS).round().astype(int), 0, len(env) - 1)
    return {"version": VERSION, "duration": round(dur, 3), "bpm": round(60 / med, 2) if med else 0,
            "manual": bool(bpm and first is not None), "meter": meter, "bar_phase": phase,
            "confidence": round(confidence(env, beats), 3), "beats": [round(float(b), 3) for b in beats],
            "strength": [round(float(env[max(0, i - 3):i + 4].max()), 2) for i in idx]}


def sidecar(path):
    return path + ".beats.json"


def load(path, **kw):
    """The track's grid, from its sidecar when that is newer than the track (and no overrides are given)."""
    side = sidecar(path)
    if not kw and os.path.exists(side) and os.path.getmtime(side) >= os.path.getmtime(path):
        with open(side, encoding="utf-8") as f:
            g = json.load(f)
        if g.get("version") == VERSION or g.get("manual"):
            return g
    g = analyze(path, **kw)
    with open(side + ".tmp", "w", encoding="utf-8") as f:
        json.dump(g, f)
    os.replace(side + ".tmp", side)
    return g


def click(path, grid, out):
    n = int(grid["duration"] * SR) + SR
    y = np.zeros(n, np.float32)
    t = np.arange(int(0.03 * SR)) / SR
    for i, b in enumerate(grid["beats"]):
        f = 1800 if i % grid["meter"] == grid["bar_phase"] else 1200
        s = int(b * SR)
        y[s:s + len(t)] += (0.5 * np.sin(2 * np.pi * f * t) * np.exp(-t * 120)).astype(np.float32)[:max(0, n - s)]
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", path, "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-",
                    "-filter_complex", "[0:a][1:a]amix=inputs=2:normalize=0:duration=first", out],
                   input=y.tobytes(), check=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("track")
    ap.add_argument("--bpm", type=float)
    ap.add_argument("--first", type=float, help="time of a bar's first beat (s); with --bpm = a fixed grid")
    ap.add_argument("--meter", type=int, default=4)
    ap.add_argument("--out")
    ap.add_argument("--save", action="store_true", help="write the sidecar that montage/lint read")
    ap.add_argument("--click")
    a = ap.parse_args()
    g = analyze(a.track, a.bpm, a.first, a.meter)
    for p in ([a.out] if a.out else []) + ([sidecar(a.track)] if a.save else []):
        with open(p, "w", encoding="utf-8") as f:
            json.dump(g, f)
    if a.click:
        click(a.track, g, a.click)
    print(f"{os.path.basename(a.track)}: {g['bpm']} BPM, {len(g['beats'])} beats, confidence {g['confidence']}, "
          f"bar phase {g['bar_phase']}, first {g['beats'][:4]}, {g['duration']:.1f} s")


if __name__ == "__main__":
    main()
