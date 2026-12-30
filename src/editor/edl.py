"""Edit Decision List (EDL): the single source of truth for an auto-assembled vlog.

The agent writes it, the review page edits it, the renderer reads it. Plain JSON at
`<project>/02 - Export/edit/edl.json`:

{
  "project": "NN - Trip Name",                  # project folder name (under ~/Desktop)
  "source_dir": "01 - Unedited",               # where the raw clips live (never modified)
  "output": {"width": 3840, "height": 2160, "fps": "30000/1001"},
  "canvas": "16:9",                            # default; "9:16" = a vertical film (1080x1920 preview, 2160x3840
                                               # final): portrait clips fill the frame (their 16:9 `fit` is
                                               # ignored), landscape clips get the blur/crop fit sideways
                                               # (crop takes "x"), titles/tags/notes use the portrait layout
                                               # clear of the YouTube mobile UI (bottom 15 %, right 12 %)
  "grades": {"default": "<ffmpeg vf chain>", "underwater": "..."},   # named color grades
  "music": [{"file": "music/track.mp3", "start": "s001", "in": 0, "gain": 0}],  # "in" skips a quiet
                                               # intro (s), "gain" in dB; a track per section, starting at
                                               # that shot; loops, crossfades into the next;
                                               # "file": null = silent "breathing room" section (the
                                               # previous track fades out over 2.5 s, the next fades in
                                               # 2.5 s before its start: make it >= ~6 s);
                                               # "xf": window (s) into this section instead of 2.5,
                                               # e.g. {"file": null, "xf": 0.1} = a hard music stop
  "voiceover": [{"file": "tts/line1.mp3", "start": "s010", "at": 0.5}],
                                               # narration / TTS layer: placed at the start shot's timeline
                                               # start + `at` s; may run across shot boundaries (a shot's
                                               # `sfx` is cut at its end); the music ducks under it.
                                               # Every line (and any tts/ file used as a shot sfx) goes
                                               # through a VO chain (high-pass, EQ, de-ess, compressor,
                                               # limiter; float WAV, cached) and is auto-levelled to the
                                               # on-camera speech loudness + `vo_offset_lu` (EDL, default
                                               # 0.5). `gain_db` on an entry = manual level instead (dB).
                                               # The old fixed `gain`: only its difference from the
                                               # episode's median line gain is kept (a relative trim);
                                               # "tts_chain": false (EDL) restores the legacy raw-file +
                                               # fixed-gain path.
                                               # Caption it with subs on the shots (cards: bake the text in)
                                               # "hit": track time wanted at the start shot; montage.snap moves
                                               # it to the nearest bar and writes `in` (see src/editor/montage.py)
  "diary": [{"start": "s012", "at": 0.4, "dur": 9.0, "text": "第一行\\n第二行 🐶", "x": 0.07, "y": 0.12}],
                                               # diary text: first person, 2-5 short lines, left-aligned thin white
                                               # with its top-left corner at (x, y); stays up across cuts. Keep it
                                               # in an empty part of the picture, never on a face; dur >= 字数/4.5
                                               # + 1.5 s (lint checks)
  "style": "classical-fast-cut",               # optional: lint reports the pace against this style's targets
  "music_volume": 0.30,                        # music gain when nobody is talking
  "music_duck": 0.08,                          # music gain under speech (subtitle intervals)
  "master": "linear",                          # final mastering: measured linear gain to -14 LUFS + 4x-oversampled
                                               # limiter, true peak re-measured on the AAC (<= -1.5 dBTP) in a
                                               # loop; "loudnorm" = the legacy dynamic-loudnorm chain (fallback)
  "dialogue_level": true,                      # render-time levelling of on-camera speech: each voice shot's
                                               # caption-window loudness is measured and a shot more than 3 LU
                                               # from the episode median is pulled to that band (-6..+8 dB);
                                               # false = off for the episode; per shot "level": false
  "denoise_voice": false,                      # highpass + FFT denoise on voice shots (boats, wind); "wind" = stronger, also tames ambient beds;
                                               # per-shot "denoise": true/false overrides
  "shots": [
    {"id": "c01", "card": {"text": "两小时后……", "sub": "", "bg": "#ffd84d"}, "clip": "",
     "in": 0, "out": 2.2, "enabled": true, "sfx": [...]},   # generated time card, no source clip;
                                               # card.image = "maps/route.mp4" (or .png) in edit/ replaces
                                               # the sunburst (route maps, diagrams); card.zoom optional
    {
      "id": "s001",                            # stable id (never reused)
      "clip": "GX015929",                      # file stem inside source_dir (.MP4)
      "in": 0.9, "out": 10.5,                  # seconds in the SOURCE clip
      "enabled": true,                         # false = cut from the video (kept for undo)
      "grade": "default",                      # key into grades
      "audio": "voice",                        # voice (1.0) | ambient (0.35) | mute
      "audio_src": "stems/GX015929_vocals.wav",  # optional: play this edit/ audio file instead of the
                                               # clip's own sound, on the SAME source timeline (t = 0 at
                                               # the clip start), e.g. a source-separated voice stem when a
                                               # car stereo / PA song is under the speech (Content ID);
                                               # in/out, skips, gain, levelling all apply as usual
      "gain_db": 0,                            # optional per-shot level (dB, -24..+12): lift a quiet/distant
                                               # speaker (e.g. a guide) before the final master; applied before
                                               # dialogue levelling, which then only corrects what's left
      "fade_in": 0, "fade_out": 0,             # seconds (video+audio)
      "afade_in": 0, "afade_out": 0,           # seconds, sound only (the picture cuts as usual)
      "title": {"text": "Day 1", "sub": "圣约翰岛 St. John", "dur": 3.0},   # optional card at shot start
      "tag": "Mongoose Junction",              # optional small place label, top-left, first 3 s
                                               # (cards too); "tag_pos": "tr" = top-right (e.g. a series
                                               # day marker on a route card whose top-left has its title);
                                               # "tag_at": source second it appears (default shot start),
                                               # "tag_dur": seconds shown (default 3)
      "subs": [{"t0": 0.96, "t1": 4.4, "text": "..."}],                     # SOURCE-clip seconds;
                                               # "kind": "note" = editor's caption on a silent shot
      "broll": [{"clip": "GX0001", "in": 2.0, "at": 5.0, "dur": 3.0, "grade": "default"}],   # optional "speed" <1 = slow-mo
                                               # cut the picture away at shot-local `at` s for
                                               # `dur` s while this shot's audio keeps playing
      "skip": [[3.1, 3.7]], "skip_on": true,   # source spans jump-cut out (pauses / 嗯啊);
                                               # skip_on=false restores them
      "skip_auto": [[3.1, 3.7]],               # (written by tighten) which skip spans are its own;
                                               # the rest of `skip` is hand-made and survives re-runs
      "beats": 2,                              # optional: length in beats of the music (or "beat" / "bar" =
                                               # end on the nearest one); montage.snap sets `out`
      "tighten": false,                        # optional: tighten leaves this shot alone
      "sfx": [{"file": "sfx/whoosh.mp3", "at": 0.0, "gain": 0.8}],   # sound effects (shot-local s)
      "speed": 4,                              # timelapse factor (audio muted when > 1)
      "marks": [{"t0": 3.0, "t1": 5.0, "x": 0.8, "y": 0.5, "label": "虎鲸"}],  # labelled arrows
                                               # pointing at (x, y) during [t0, t1] (source s)
      "spots": [{"t0": 2.0, "t1": 5.0, "x": 0.6, "y": 0.55, "r": 0.16, "label": "白狮子"}],
                                               # spotlight: dim the frame except a soft circle (radius r
                                               # = fraction of frame height) on a subject hiding behind a
                                               # fence / in shade, ring + label; fades 0.3 s (source s)
      "gauge": {"from": 0, "to": -80, "max": -230, "label": "地下深度", "unit": "米", "step": 50,
                "fade_in": false, "fade_out": false},   # animated meter panel (right edge): value
                                               # eases from→to over the shot (optional t0/t1, shot-local
                                               # s); chain shots (to → next from) for a running depth count
      "pip": [{"file": "maps/mini.mp4", "t0": 0, "t1": 6, "x": 0.7, "y": 0.06, "w": 0.26}],
                                               # picture-in-picture inset (white frame, alpha fades) for
                                               # [t0, t1] shot-local s: an edit/ still/animation (live
                                               # mini-map) or {"clip", "in", "grade", "speed"} = a second
                                               # angle / reaction; optional aspect, border, fade;
                                               # "under_subs": true = drawn below titles/tags/captions
                                               # (full-frame illustration while someone keeps talking)
      "zoom": {"from": 1.0, "to": 1.3, "x": 0.5, "y": 0.5},   # Ken Burns push/pull toward
                                               # focal point (x, y as 0-1 of the frame)
      "note": "why this shot"                  # agent's rationale, shown in review
    }
  ]
}

Subtitle times are in source-clip seconds, so trimming a shot's in/out automatically drops
or clips the captions that fall outside it.
"""
import json
import os

AUDIO_GAIN = {"voice": 1.0, "ambient": 0.35, "mute": 0.0}



def jobs(default):
    """Worker count for parallel ffmpeg (scan/render). Several episodes can run at once on one Mac,
    so a supervisor can throttle live: env YT_EDITOR_JOBS, else ~/.config/yt-editor/jobs, else default."""
    for raw in (os.environ.get("YT_EDITOR_JOBS"),):
        if raw and raw.strip().isdigit():
            return max(1, int(raw))
    try:
        with open(os.path.expanduser("~/.config/yt-editor/jobs")) as f:
            return max(1, int(f.read().strip()))
    except (OSError, ValueError):
        return default

def project_dir(project):
    """Resolve a project given as a path or a bare folder name. Projects get moved (e.g. from
    ~/Desktop/202512/ up to ~/Desktop/ once edited), so fall back to finding a folder with the same
    name on the Desktop or one level below it."""
    p = os.path.expanduser(project)
    if os.path.isdir(p):
        return p
    name = os.path.basename(os.path.normpath(p))
    desk = os.path.expanduser("~/Desktop")
    cand = os.path.join(desk, name)
    if os.path.isdir(cand):
        return cand
    for sub in sorted(os.listdir(desk)) if os.path.isdir(desk) else []:
        c = os.path.join(desk, sub, name)
        if os.path.isdir(c):
            return c
    return os.path.join(desk, project)


def edit_dir(project):
    return os.path.join(project_dir(project), "02 - Export", "edit")


def edl_path(project):
    return os.path.join(edit_dir(project), "edl.json")


def load(project):
    with open(edl_path(project), encoding="utf-8") as f:
        return json.load(f)


def save(project, edl):
    os.makedirs(edit_dir(project), exist_ok=True)
    tmp = edl_path(project) + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(edl, f, ensure_ascii=False, indent=1)
    os.replace(tmp, edl_path(project))


def clip_path(edl, clip):
    return os.path.join(project_dir(edl["project"]), edl.get("source_dir", "01 - Unedited"), clip + ".MP4")


def audio_path(edl, shot):
    """Where a shot's own sound comes from: its `audio_src` (an edit/ file on the clip's timeline, e.g. a
    voice stem with a background song separated out) or else the raw clip."""
    if shot.get("audio_src"):
        return os.path.join(edit_dir(edl["project"]), shot["audio_src"])
    return clip_path(edl, shot["clip"])


def input_args(edl, clip):
    """ffmpeg input options for a raw clip. DJI Pocket clips can carry a bogus display matrix (rotate
    90/-90/180) although the stored picture is upright; list such clips in the EDL's
    `"noautorotate": [clip, ...]` so ffmpeg decodes the stored frame as is."""
    return ["-noautorotate"] if clip in set(edl.get("noautorotate", [])) else []


_PORTRAIT = {}


def is_portrait(edl, clip):
    """True when a raw clip displays taller than wide (phone/Pocket vertical video), honouring the
    display matrix unless the clip is listed in `noautorotate`."""
    key = (clip_path(edl, clip), clip in set(edl.get("noautorotate", [])))
    if key not in _PORTRAIT:
        import subprocess
        out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                              "stream=width,height:stream_side_data=rotation", "-of", "json", key[0]],
                             capture_output=True, text=True).stdout
        try:
            s = json.loads(out)["streams"][0]
            w, h = s["width"], s["height"]
            rot = next((abs(int(float(d["rotation"]))) for d in s.get("side_data_list", []) if "rotation" in d), 0)
            if rot in (90, 270) and not key[1]:
                w, h = h, w
            _PORTRAIT[key] = h > w
        except (KeyError, IndexError, ValueError):
            _PORTRAIT[key] = False
    return _PORTRAIT[key]


def canvas(edl):
    """'16:9' (default) or '9:16' (a vertical film; see the EDL `canvas` key)."""
    return "9:16" if str(edl.get("canvas", "16:9")).replace(" ", "") in ("9:16", "portrait", "vertical") else "16:9"


def is_vertical(edl):
    return canvas(edl) == "9:16"


def fit_of(edl, item):
    """How a shot / B-roll entry fills the 16:9 frame: None (landscape clip, plain scale), or for a
    vertical clip {"mode": "blur"} (default: the sharp portrait centred over a blurred, dimmed copy of
    itself), {"mode": "black"} (plain pillarbox, for dark night footage) or {"mode": "crop", "y": 0.0-1.0}
    (fill the width, keep the band at `y`). blur/black take `"x"` (portrait centre, frame fraction, default 0.5;
    e.g. 0.33 with a second vertical clip as a `pip` on the right = a side-by-side diptych). Set per shot with
    `"fit": "crop"` / `"fit": {"mode": "crop", "y": 0.35}`; `"fit": "stretch"` = old behaviour.
    On a 9:16 canvas it is the other way round: portrait clips fill the frame (None) and a landscape clip
    gets the fit (`"vfit"` overrides `fit` there; crop takes "x" = which band of the width to keep)."""
    if is_vertical(edl):
        if not item.get("clip") or is_portrait(edl, item["clip"]):
            return None
        f = item.get("vfit", "blur")
        if f == "stretch":
            return None
        f = dict({"mode": f} if isinstance(f, str) else f)
        f.setdefault("mode", "blur")
        if f["mode"] == "crop":
            f.setdefault("x", 0.5)
        f["sideways"] = True
        return f
    f = item.get("fit")
    if f == "stretch" or not item.get("clip") or not is_portrait(edl, item["clip"]):
        return None
    if isinstance(f, str):
        f = {"mode": f}
    f = dict(f or {})
    f.setdefault("mode", "blur")
    if f["mode"] == "crop":
        f.setdefault("y", 0.5)
    return f


def active_shots(edl):
    return [s for s in edl["shots"] if s.get("enabled", True) and s["out"] > s["in"]]


def kept_ranges(shot):
    """Source ranges that survive inside [in, out] after removing `skip` spans (pauses, fillers).
    `skip_on: false` restores them without losing the detected spans."""
    rs, cur = [], shot["in"]
    for a, b in sorted(shot.get("skip", []) if shot.get("skip_on", True) else []):
        a, b = max(a, shot["in"]), min(b, shot["out"])
        if b - a <= 0.02 or a < cur:
            continue
        rs.append((cur, a)); cur = b
    rs.append((cur, shot["out"]))
    return [(a, b) for a, b in rs if b - a > 0.02]


def speed(shot):
    """Playback speed factor (timelapse). >1 speeds up; audio is muted for sped-up shots."""
    return max(0.25, float(shot.get("speed", 1.0) or 1.0))


def shot_dur(shot):
    if "_qdur" in shot:  # frame-quantized length, set by the renderer for exact timeline math
        return shot["_qdur"]
    return sum(b - a for a, b in kept_ranges(shot)) / speed(shot)


def src_to_local(shot, t):
    """Source-clip time -> time inside the rendered shot (skipped spans collapse)."""
    acc, k = 0.0, speed(shot)
    for a, b in kept_ranges(shot):
        if t <= b:
            return (acc + max(0.0, t - a)) / k
        acc += b - a
    return acc / k


def shot_subs(shot):
    """Subtitles of a shot, clipped to [in, out] and mapped to shot-local time."""
    out = []
    for s in shot.get("subs", []):
        t0, t1 = max(s["t0"], shot["in"]), min(s["t1"], shot["out"])
        l0, l1 = src_to_local(shot, t0), src_to_local(shot, t1)
        text, kind = s["text"].strip(), s.get("kind", "speech")
        if text.startswith("※"):  # legacy marker for an editor note: never render the symbol
            text, kind = text.lstrip("※ ").strip(), "note"
        if l1 - l0 >= 0.3 and text:
            d = {"t0": l0, "t1": l1, "text": text, "kind": kind}
            if s.get("pos"):
                d["pos"] = s["pos"]
            out.append(d)
    return out


def timeline(edl):
    """[(shot, start_on_timeline)] for enabled shots, plus total duration."""
    t, rows = 0.0, []
    for s in active_shots(edl):
        rows.append((s, t))
        t += shot_dur(s)
    return rows, t


def timeline_subs(edl):
    rows, _ = timeline(edl)
    return [{"t0": st + x["t0"], "t1": st + x["t1"], "text": x["text"], "kind": x["kind"]}
            for s, st in rows for x in shot_subs(s)]


def _ts(t):
    ms = int(round(t * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def to_srt(subs):
    return "\n".join(f"{i}\n{_ts(s['t0'])} --> {_ts(s['t1'])}\n{s['text']}\n"
                     for i, s in enumerate(subs, 1))
