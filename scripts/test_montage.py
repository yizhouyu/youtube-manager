"""montage.snap / cover, lint pace + diary checks, diary overlay and its spread over shots (no rendering)."""
import os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from src.editor import beats as B, edl as E, lint as L, montage as M, overlays as O, render as R

FPS = 30000 / 1001


def grid(path, bpm, first, dur=200.0, meter=4):
    open(path, "wb").close()
    p, x, bs = 60 / bpm, first % (60 / bpm), []
    while x < dur:
        bs.append(x)
        x += p
    import json
    json.dump({"version": B.VERSION, "duration": dur, "bpm": bpm, "manual": True, "meter": meter,
               "bar_phase": round((first - bs[0]) / p) % meter, "confidence": 1, "beats": bs, "strength": []},
              open(B.sidecar(path), "w"))


with tempfile.TemporaryDirectory() as d:
    proj = os.path.join(d, "p")
    ed = os.path.join(proj, "02 - Export", "edit")
    os.makedirs(os.path.join(ed, "music"))
    grid(os.path.join(ed, "music", "a.mp3"), 108, 0.4)
    grid(os.path.join(ed, "music", "b.mp3"), 93.7, 1.1, dur=20.0)      # shorter than its section: it loops
    shot = lambda i, dur, **k: dict({"id": f"s{i}", "clip": f"C{i}", "in": 1.0, "out": 1.0 + dur, "audio": "mute"}, **k)
    shots = [shot(i, 1.0, beats=1) for i in range(30)]
    shots += [shot(30, 5.37)] + [shot(i, 2.0, beats=2) for i in range(31, 40)]          # talk, then beats again
    shots += [shot(40, 6.3, beats="bar", speed=0.5)] + [shot(i, 1.0, beats=2) for i in range(41, 70)]
    edl = {"project": proj, "shots": shots, "style": "classical-fast-cut", "music_volume": 0.3,
           "music": [{"file": "music/a.mp3", "start": "s0", "hit": 9.0}, {"file": "music/b.mp3", "start": "s41", "hit": 0.2}]}
    w = M.snap(edl, check_len=False)
    assert not w, w
    rows = M.grid_check(edl)
    assert len(rows) > 60 and all(-2.1 <= f <= 0 for _s, _t, f in rows), [r for r in rows if not -2.1 <= r[2] <= 0]
    # the first section has no crossfade, the later one starts `xf` before its shot; both hit a bar start
    a, b = edl["music"]
    ga, gb = (B.load(os.path.join(ed, x["file"])) for x in (a, b))
    bar = lambda g, t: min(abs(t - x) for x in g["beats"][g["bar_phase"]::4])
    assert bar(ga, a["in"] + 1 / FPS) < 0.02, a
    assert bar(gb, b["in"] + R.section_xf(b) + 1 / FPS) < 0.02, b
    one = [E.shot_dur(s) for s in shots[:30]]
    assert 0.5 < min(one) and max(one) < 0.62 and abs(sum(one) - 30 * 60 / 108) < 0.05, sum(one)
    before = [s["out"] for s in shots]
    M.snap(edl, check_len=False)
    assert before == [s["out"] for s in shots], "snap is stable"
    shots[5]["out"] += 0.1
    assert any("after the beat" in x for x in L.beat_cuts(edl))
    M.snap(edl, check_len=False)
    assert not L.beat_cuts(edl)

    # cover: back to back, the speaker returns for the end, `at` skips over cut-out spans
    talk = {"id": "t", "clip": "T", "in": 10.0, "out": 20.0, "skip": [[12.0, 13.0]], "audio": "voice"}
    end = M.cover(talk, [("A", 0), ("B", 5.0, 2.0), ("C", 1), ("D", 1), ("E", 1), ("F", 1)], start=1.0, keep_last=2.0)
    assert abs(end - 7.0) < 1e-6 and len(talk["broll"]) == 4, talk["broll"]
    loc = [E.src_to_local(talk, talk["in"] + b["at"]) for b in talk["broll"]]
    assert all(abs(x - y) < 2e-3 for x, y in zip(loc, (1.0, 2.7, 4.7, 6.4))), loc
    pics, _ = L.picture_lengths({"shots": [talk], "project": proj})
    assert [round(p[1], 1) for p in pics] == [1.0, 1.7, 2.0, 1.7, 0.6, 2.0], pics

    # pace + diary checks
    slow = {"project": proj, "style": "classical-fast-cut", "shots": [shot(i, 9.0) for i in range(6)]}
    assert len(L.pace(slow)[1]) == 3, L.pace(slow)
    assert L.pace(edl)[0]["median"] < 1.4 and len(L.pace(edl)[1]) == 2, L.pace(edl)    # beats all the way through: too fast
    slow["diary"] = [{"start": "s0", "at": 1, "dur": 3.0, "text": "今天去看了好多好多小狗\n每一只都想带回家 🐶"},
                     {"start": "s0", "at": 3, "dur": 9.0, "text": "第二条"}]
    ws = L.diary_text(slow)
    assert any("needs" in x for x in ws) and any("overlaps" in x for x in ws), ws

    # one entry over several shots: fades only at its two ends
    many = {"project": proj, "shots": [shot(i, 1.0) for i in range(5)],
            "diary": [{"start": "s1", "at": 0.5, "dur": 2.0, "text": "x"}]}
    R.attach_diary(many, many["shots"])
    got = [s.get("_diary") for s in many["shots"]]
    assert got[0] is None and got[4] is None and [len(g) for g in got[1:4]] == [1, 1, 1], got
    assert [(g[0]["fi"] > 0, g[0]["fo"] > 0) for g in got[1:4]] == [(True, False), (False, False), (False, True)], got

    # the overlay: ink at the left, nothing in the right half; text that can't fit raises
    from PIL import Image
    im = Image.open(O.diary("今天看了 300 只狗\n一只都没带走 🥲", 1920, 1080, d, 0.07, 0.12))
    bb = im.getchannel("A").point(lambda p: 255 if p > 200 else 0).getbbox()
    assert 120 < bb[0] < 150 and 120 < bb[1] < 170 and bb[2] < 960, bb
    try:
        O.diary("很" * 60, 1920, 1080, d)
        raise SystemExit("too long a line must raise")
    except ValueError:
        pass
print("ok montage")
