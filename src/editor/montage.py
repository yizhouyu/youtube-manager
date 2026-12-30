"""Beat montage: lay shots on the music's beats, cover talk with short B-roll. Works on ordinary EDL shots.

In an EDL (usually from the episode's build script):

  music entry   "hit": 32.0        the track time wanted at the section's first shot; `snap` moves it to the nearest
                                   bar start and writes the entry's `in` (crossfade included)
  shot          "beats": 2         this shot lasts 2 beats: `snap` sets `out` so the NEXT cut lands on the grid
                                   (0.5, 1, 2, 4 ...; after a talking shot that ends off the grid the first one
                                   absorbs the difference)
                "beats": "beat"    keep the length, but move the end to the nearest beat (within half a beat)
                "beats": "bar"     same, to the nearest bar start (scene change, section change)

    python -m src.editor.montage "<project>"            # snap edl.json in place, print the grid check
    python -m src.editor.montage "<project>" --check    # only report where the cuts sit against the beats

Cuts land `lead` frames (default 1) before the beat, never after it. Music time follows the renderer exactly
(render.music_bed): track time at a section's first shot = `in` + its crossfade, `in` alone for the first section.
Everything is computed on frame-quantized durations, so the grid holds over minutes without drift.
"""
import argparse
import bisect
import math
import os
import subprocess
from fractions import Fraction

from . import beats as B
from . import edl as E

LEAD = 1


def _fps(edl):
    return float(Fraction(edl.get("output", {}).get("fps", "30000/1001")))


class Clock:
    """Beats of one music section in section-relative seconds (0 = the section's first shot)."""

    def __init__(self, grid, offset):
        self.off, self.dur = offset, grid["duration"]
        self.b, self.meter, self.phase = grid["beats"], grid.get("meter", 4), grid.get("bar_phase", 0)
        self.per = 60.0 / grid["bpm"] if grid.get("bpm") else 0.5

    def _loops(self, t):              # the renderer loops a track that is shorter than its section
        n = math.floor((t + self.off) / self.dur) if self.dur else 0
        return n, t + self.off - n * self.dur

    def index(self, t):
        """Fractional beat index at section time t."""
        n, x = self._loops(t)
        b, N = self.b, len(self.b)
        if x <= b[0]:
            i = (x - b[0]) / self.per
        elif x >= b[-1]:
            i = N - 1 + (x - b[-1]) / self.per
        else:
            k = bisect.bisect_right(b, x) - 1
            i = k + (x - b[k]) / (b[k + 1] - b[k])
        return i + n * N

    def time(self, i):
        """Section time of a (fractional) beat index."""
        N = len(self.b)
        n, k = divmod(i, N)
        k0 = int(k)
        t = self.b[k0] + (k - k0) * ((self.b[k0 + 1] - self.b[k0]) if k0 + 1 < N else self.per)
        return t + n * self.dur - self.off

    def nearest(self, t, bar=False):
        i = self.index(t)
        if not bar:
            return self.time(round(i))
        return self.time(round((i - self.phase) / self.meter) * self.meter + self.phase)


def sections(edl):
    """[(first shot id, entry, is_first_section)] in shot order, as the renderer orders them."""
    from .render import music_sections
    _rows, total = E.timeline(edl)
    by_start = {}
    rows = E.timeline(edl)[0]
    for k, (path, t0, _t1, entry) in enumerate(music_sections(edl, total)):
        sid = next((s["id"] for s, st in rows if st >= t0 - 1e-6), None)
        by_start[sid] = (path, entry, k == 0)
    return by_start


def _offset(entry, first):
    from .render import section_xf
    return float(entry.get("in", 0.0)) + (0.0 if first else section_xf(entry))


def place_hits(edl):
    """Resolve every music entry's `hit` into `in`, so a bar starts one LEAD after the section's first cut."""
    from .render import section_xf
    fps = _fps(edl)
    for _sid, (path, entry, first) in sections(edl).items():
        if entry.get("hit") is None or not path:
            continue
        g = B.load(path)
        c = Clock(g, 0.0)
        t = c.nearest(float(entry["hit"]), bar=True)
        while t < (0.05 if first else 0.1):
            t = c.time(c.index(t) + c.meter)
        t -= edl.get("beat_lead", LEAD) / fps
        xf = 0.0 if first else section_xf(entry)
        if t < xf:                    # not enough music before the hit: a shorter crossfade
            entry["xf"] = round(max(0.02, t), 3)
            xf = entry["xf"]
        entry["in"] = round(max(0.0, t - xf), 4)


_LEN = {}


def clip_len(edl, clip):
    p = E.clip_path(edl, clip)
    if p not in _LEN:
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p],
                           capture_output=True, text=True)
        _LEN[p] = float(r.stdout.strip() or 0) or None
    return _LEN[p]


def snap(edl, lead=None, check_len=True):
    """Set `out` of every shot that has `beats`. -> warnings (a clip too short for its beats, no grid)."""
    fps = _fps(edl)
    lead = edl.get("beat_lead", LEAD) if lead is None else lead
    place_hits(edl)
    warns, secs = [], sections(edl)
    clock, F0, F = None, 0, 0
    for s in E.active_shots(edl):
        if s["id"] in secs:
            path, entry, first = secs[s["id"]]
            clock, F0 = (Clock(B.load(path), _offset(entry, first)) if path else None), F
        n = max(1, round(E.shot_dur(s) * fps))
        want = s.get("beats")
        if want and clock is None:
            warns.append(f"{s['id']}: beats set but no music here")
        elif want:
            t = (F - F0 + lead) / fps
            if want in ("beat", "bar"):
                end = clock.nearest(t + n / fps, bar=want == "bar")
            else:
                i, step = clock.index(t), float(want)
                q = 1 if step >= 1 else step
                j = round((i + step) / q) * q
                if j - i < 0.55 * step:
                    j += q
                end = clock.time(j)
            m = math.floor((end * fps) + 1e-6) - lead - (F - F0)
            if m < 4:
                warns.append(f"{s['id']}: no room to reach a beat")
            else:
                s["out"] = round(s["out"] + (m / fps - E.shot_dur(s)) * E.speed(s), 4)
                n = m
                got = max(1, round(E.shot_dur(s) * fps))
                if got != n:
                    warns.append(f"{s['id']}: {got} frames instead of {n} (a skip span near its end?)")
                    n = got
                if check_len and s.get("clip"):
                    L = clip_len(edl, s["clip"])
                    if L and s["out"] > L - 0.03:
                        warns.append(f"{s['id']}: out {s['out']:.2f} past the end of the clip ({L:.2f} s)")
        F += n
    return warns


def grid_check(edl):
    """[(shot id that starts at the cut, timeline s, frames late)] for cuts between two beat shots: 0 / negative =
    on or before the beat, positive = late."""
    fps = _fps(edl)
    secs, out = sections(edl), []
    clock, F0, F, prev = None, 0, 0, None
    for s in E.active_shots(edl):
        if s["id"] in secs:
            path, entry, first = secs[s["id"]]
            clock, F0 = (Clock(B.load(path), _offset(entry, first)) if path else None), F
        if clock and prev is not None and prev.get("beats"):
            t = (F - F0) / fps
            i, q = clock.index(t), min([1.0] + [float(x["beats"]) for x in (prev,) if not isinstance(x["beats"], str)])
            near = clock.time(round((i + 0.02) / q) * q)
            out.append((s["id"], F / fps, round((t - near) * fps, 1)))
        F += max(1, round(E.shot_dur(s) * fps))
        prev = s
    return out


def local_to_src(shot, t):
    """Shot-local seconds -> source seconds (across `skip` spans)."""
    k = E.speed(shot)
    for a, b in E.kept_ranges(shot):
        if t * k <= b - a + 1e-9:
            return a + t * k
        t -= (b - a) / k
    return shot["out"]


def cover(shot, picks, start=0.0, end=None, every=1.7, keep_last=0.0):
    """B-roll over a talking shot: `picks` = [(clip, in) | (clip, in, dur) | dict(clip=, in=, dur=, speed=)] laid back
    to back from shot-local `start` to `end` (default the shot's end minus `keep_last`, so the speaker is back on
    screen for the last words). The sound keeps running. Appends to shot["broll"] and returns the local end."""
    total = E.shot_dur(shot)
    end = total - keep_last if end is None else min(end, total)
    t = start
    for p in picks:
        p = dict(p) if isinstance(p, dict) else dict(zip(("clip", "in", "dur"), p))
        d = min(float(p.pop("dur", 0) or every), end - t)
        if d < 0.3:
            break
        shot.setdefault("broll", []).append(dict(p, at=round(local_to_src(shot, t) - shot["in"], 3), dur=round(d, 3)))
        t += d
    return t


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("project")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    edl = E.load(a.project)
    if not a.check:
        for w in snap(edl):
            print("warn", w)
        E.save(a.project, edl)
    rows = grid_check(edl)
    late = [r for r in rows if r[2] > 0]
    print(f"{len(rows)} beat cuts, {len(late)} late, {sum(1 for r in rows if r[2] < -3)} more than 3 frames early")
    for sid, t, f in rows:
        if f > 0 or f < -3:
            print(f"  {sid} at {int(t // 60)}:{t % 60:05.2f}: {f:+.1f} frames")


if __name__ == "__main__":
    main()
