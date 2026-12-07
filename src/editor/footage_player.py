"""Raw footage player: watch every unedited clip of a trip back-to-back.

    ./venv/bin/python -m src.editor.footage_player "<project>" [--port 8765]

Plays `<project>/01 - Unedited/*.MP4` in capture order (ffprobe creation_time, then
filename) as one continuous stream, with speed presets, a whole-trip timeline, a clip list
with thumbnails and per-clip captions (`02 - Export/edit/scan/srt/<CLIP>.srt`).

Works with or without an EDL. When `02 - Export/edit/edl.json` exists, the timeline shows
which parts of each raw clip end up in the current cut (enabled shots' kept ranges plus
b-roll inserts); the page re-reads it every 10 s so it tracks an edit in progress.

Read-only: nothing inside the source folder is ever written. Probe results and thumbnails
are cached under /tmp/yt-editor/<project>/. Hovering the timeline shows a thumbnail of that
moment (YouTube-style storyboard, see storyboard.py), cached per clip in
`02 - Export/edit/.storyboard/raw/<clip>/` and made in the background on first play/hover.
"""
import argparse
import json
import os
import re
import subprocess
import threading
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote

from flask import Flask, Response, abort, jsonify, send_file

from . import edl as E
from . import questions as QS
from . import chat as CHAT
from . import theme as THEME
from . import storyboard as SB
from . import appbridge as AB
from . import shorts_page as SHORTS
from . import final_page as FINAL

CACHE_ROOT = "/tmp/yt-editor"
DEFAULT_SOURCE = "01 - Unedited"

app = Flask(__name__)
PROJECT = None            # absolute project dir
_lock = threading.Lock()
_clips = {"key": None, "list": []}
_thumb_sem = threading.Semaphore(3)
QS.register(app, lambda: PROJECT)
CHAT.register(app, lambda: PROJECT)
SHORTS.register(app, lambda: PROJECT)   # /shorts: the 审片 app's Shorts tab (same chat thread)
FINAL.register(app, lambda: PROJECT)    # /final: the 审片 app's 终版 tab, the --final master (same chat thread)


# ---------------------------------------------------------------- helpers

def cache_dir(*sub):
    d = os.path.join(CACHE_ROOT, os.path.basename(PROJECT.rstrip("/")), *sub)
    os.makedirs(d, exist_ok=True)
    return d


def load_edl():
    try:
        return E.load(PROJECT)
    except (OSError, ValueError):
        return None


def source_dir():
    edl = load_edl()
    sub = (edl or {}).get("source_dir") or DEFAULT_SOURCE
    return os.path.join(PROJECT, sub)


def proofread():
    """Captions count as proofread once scan/.proofread exists OR checkpoint C7 is marked done: 133–137 marked C7
    with `checkpoint done C7` but never ran `captions_clean --mark-proofread`, so the 素材 page showed no captions
    at all (creator 12/06: 「133-137 的素材审片页都没有能看到字幕 这是 bug」)."""
    if os.path.exists(os.path.join(E.edit_dir(PROJECT), "scan", ".proofread")):
        return True
    try:
        from .checkpoint import load as ck_load
        return "C7" in ck_load(PROJECT).get("done", {})
    except (OSError, ValueError):
        return False


def srt_path(clip):
    """Only PROOFREAD captions are ever shown (edit/scan/srt_clean, see captions_clean.py);
    raw whisper output never reaches the page. Re-proofread when the edit or glossary changed."""
    path = os.path.join(E.edit_dir(PROJECT), "scan", "srt_clean", clip + ".srt")
    if not proofread():
        return path + ".not-yet"  # the agent hasn't proofread this project yet: show no captions
    raw = os.path.join(E.edit_dir(PROJECT), "scan", "srt", clip + ".srt")
    if os.path.exists(raw) and not AB.RO:   # read-only project: show the proofread captions as they are
        deps = [E.edl_path(PROJECT), os.path.join(E.edit_dir(PROJECT), "glossary.json"), raw]
        newest = max((os.path.getmtime(d) for d in deps if os.path.exists(d)), default=0)
        if not os.path.exists(path) or os.path.getmtime(path) < newest:
            from .captions_clean import clean_project
            clean_project(PROJECT)
    return path


def probe(path):
    try:
        out = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration:format_tags=creation_time",
             "-of", "json", path], capture_output=True, text=True, timeout=60).stdout
        fmt = json.loads(out).get("format", {})
        return {"dur": float(fmt.get("duration") or 0),
                "ctime": (fmt.get("tags") or {}).get("creation_time", "")}
    except Exception:
        return {"dur": 0.0, "ctime": ""}


_TS = re.compile(r"(\d+):(\d+):(\d+)[,.](\d+)\s*-->\s*(\d+):(\d+):(\d+)[,.](\d+)")


def parse_srt(path):
    try:
        with open(path, encoding="utf-8-sig") as f:
            blocks = re.split(r"\n\s*\n", f.read().replace("\r", ""))
    except OSError:
        return []
    out = []
    for b in blocks:
        lines = [x for x in b.strip().split("\n") if x.strip()]
        for i, ln in enumerate(lines):
            m = _TS.search(ln)
            if m:
                g = [int(x) for x in m.groups()]
                t0 = g[0] * 3600 + g[1] * 60 + g[2] + g[3] / 1000
                t1 = g[4] * 3600 + g[5] * 60 + g[6] + g[7] / 1000
                text = " ".join(lines[i + 1:]).strip()
                if text:
                    out.append({"t0": t0, "t1": t1, "text": text})
                break
    return out


def clip_list():
    """All raw clips in capture order, with duration / capture time / first caption line.
    Probe results are cached on disk keyed by file size + mtime."""
    src = source_dir()
    try:
        names = sorted(f for f in os.listdir(src)
                       if f.lower().endswith(".mp4") and not f.startswith("."))
    except OSError:
        names = []
    stats = {}
    for n in names:
        st = os.stat(os.path.join(src, n))
        stats[n] = f"{st.st_size}:{int(st.st_mtime)}"
    key = (src, tuple(sorted(stats.items())))
    with _lock:
        if _clips["key"] == key:
            return _clips["list"]
        cache_file = os.path.join(cache_dir(), "rawprobe.json")
        try:
            with open(cache_file, encoding="utf-8") as f:
                cache = json.load(f)
        except (OSError, ValueError):
            cache = {}
        todo = [n for n in names if cache.get(n, {}).get("stat") != stats[n]]
        with ThreadPoolExecutor(8) as ex:
            for n, r in zip(todo, ex.map(lambda n: probe(os.path.join(src, n)), todo)):
                cache[n] = dict(r, stat=stats[n])
        with open(cache_file + ".tmp", "w", encoding="utf-8") as f:
            json.dump(cache, f)
        os.replace(cache_file + ".tmp", cache_file)
        rows = []
        for n in names:
            stem = os.path.splitext(n)[0]
            c = cache[n]
            if not c["dur"] or c["dur"] < 0.1:
                continue   # a broken stub (127's 0436: 1 KB, no streams) never loads, so playback stalled on it
            subs = parse_srt(srt_path(stem))
            ct = c["ctime"]
            # show the camera clock as written; no timezone conversion
            m = re.match(r"\d{4}-(\d\d)-(\d\d)T(\d\d):(\d\d)", ct)
            rows.append({"clip": stem, "file": n, "dur": round(c["dur"], 3), "ctime": ct,
                         "clock": f"{m[1]}-{m[2]} {m[3]}:{m[4]}" if m else "",
                         "first": subs[0]["text"] if subs else "",
                         "has_srt": bool(subs)})
        rows.sort(key=lambda r: (r["ctime"] or "9999", r["clip"]))
        label_days(rows)
        _clips["key"], _clips["list"] = key, rows
        return rows


DAY_GAP = 6 * 3600


def label_days(rows):
    """Camera clocks are often off by hours, so wall-clock times mislead. Group clips into
    shooting days (a new day starts after a > 6 h gap) and label each clip with its offset
    from that day's first clip: "第1天 · +0:14". The raw camera clock stays in `clock`."""
    day, day0, prev_end = 0, None, None
    for r in rows:
        try:
            t = datetime.strptime(r["ctime"][:19], "%Y-%m-%dT%H:%M:%S").timestamp()
        except ValueError:
            t = None
        if t is None:
            r["day"], r["when"] = day or 1, f"第{day or 1}天"
            continue
        if prev_end is None or t - prev_end > DAY_GAP:
            day, day0 = day + 1, t
        prev_end = max(prev_end or t, t + r["dur"])
        m = int((t - day0) // 60)
        r["day"], r["when"] = day, f"第{day}天 · +{m // 60}:{m % 60:02d}"


def clip_file(name):
    """Whitelisted clip -> absolute path, else 404."""
    for r in clip_list():
        if r["clip"] == name:
            return os.path.join(source_dir(), r["file"])
    abort(404)


def merge(rs):
    out = []
    for a, b in sorted(rs):
        if out and a <= out[-1][1] + 0.05:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return [[round(a, 2), round(b, 2)] for a, b in out]


def usage():
    """{clip: [[a, b], ...]} source ranges used by the current cut, or None without an EDL."""
    edl = load_edl()
    if not edl or not isinstance(edl.get("shots"), list):
        return None
    used = {}
    for s in edl["shots"]:
        try:
            if not s.get("enabled", True) or s["out"] <= s["in"]:
                continue
            used.setdefault(s["clip"], []).extend(E.kept_ranges(s))
            for b in s.get("broll") or []:
                a = float(b.get("in", 0))
                used.setdefault(b["clip"], []).append((a, a + float(b.get("dur", 0))))
        except (KeyError, TypeError, ValueError):
            continue
    return {c: merge(rs) for c, rs in used.items()}


# ---------------------------------------------------------------- routes

@app.get("/")
def index():
    return Response(PAGE.replace("__TITLE__", os.path.basename(PROJECT.rstrip("/"))),
                    mimetype="text/html")


@app.get("/api/clips")
def api_clips():
    return jsonify(clip_list())


@app.get("/api/usage")
def api_usage():
    u = usage()
    return jsonify({"has_edl": u is not None, "used": u or {}})


@app.get("/api/srt/<name>")
def api_srt(name):
    clip_file(name)
    return jsonify(parse_srt(srt_path(name)))


def norot():
    return set((load_edl() or {}).get("noautorotate", []))


def upright(name, src):
    """Clips in the EDL's `noautorotate` carry a bogus display matrix, so the browser would play them
    sideways / upside down. Serve a stream-copied file with the matrix zeroed (seconds, no re-encode)."""
    out = os.path.join(cache_dir("upright"), name + ".mp4")
    if not os.path.isfile(out) or os.path.getmtime(out) < os.path.getmtime(src):
        with _thumb_sem:
            tmp = out + ".tmp.mp4"
            r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-display_rotation:v:0", "0", "-i", src,
                                "-map", "0:v:0", "-map", "0:a?", "-c", "copy", "-movflags", "+faststart", tmp],
                               capture_output=True, timeout=600)
            if r.returncode != 0:
                return src
            os.replace(tmp, out)
    return out


def storyboard(name):
    """Storyboard index for a raw clip (queued in the background when missing). Built from the
    original file with -noautorotate for the `noautorotate` clips, so it matches what plays."""
    src = clip_file(name)
    j = SB.request(src, os.path.join(E.edit_dir(PROJECT), SB.SUB, "raw", name), name in norot())
    j["base"] = f"/storyboard/raw/{quote(name)}/"
    return j


@app.get("/api/storyboard/<name>")
def api_storyboard(name):
    return jsonify(storyboard(name))


@app.get("/storyboard/raw/<name>/<sheet>")
def storyboard_sheet(name, sheet):
    clip_file(name)
    if not SB.SHEET_RE.fullmatch(sheet):
        abort(404)
    p = os.path.join(E.edit_dir(PROJECT), SB.SUB, "raw", name, sheet)
    if not os.path.isfile(p):
        abort(404)
    return send_file(p, mimetype="image/jpeg", max_age=86400)   # URLs carry ?k=<source key>


@app.get("/clip/<name>")
def clip(name):
    src = clip_file(name)
    storyboard(name)
    if name in norot():
        src = upright(name, src)
    return send_file(src, mimetype="video/mp4", conditional=True)


@app.get("/thumb/<name>")
def thumb(name):
    src = clip_file(name)
    dur = next((r["dur"] for r in clip_list() if r["clip"] == name), 0) or 0
    out = os.path.join(cache_dir("rawthumbs"), name + ".jpg")
    if not os.path.isfile(out):
        with _thumb_sem:
            if not os.path.isfile(out):
                tmp = out + ".tmp.jpg"
                for tt in (dur * 0.25, 0.0):
                    subprocess.run(
                        ["ffmpeg", "-v", "error", "-y", *(["-noautorotate"] if name in norot() else []),
                         "-ss", f"{tt:.2f}", "-i", src,
                         "-frames:v", "1", "-vf", "scale=240:-2", "-q:v", "5", tmp],
                        capture_output=True, timeout=60)
                    if os.path.isfile(tmp) and os.path.getsize(tmp) > 0:
                        os.replace(tmp, out)
                        break
    if not os.path.isfile(out):
        abort(404)
    return send_file(out, mimetype="image/jpeg", max_age=86400)


# ---------------------------------------------------------------- page

PAGE = r"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__ · 原片预览</title>
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E%3Cdefs%3E%3ClinearGradient id='g' x1='0' y1='0' x2='1' y2='1'%3E%3Cstop offset='0' stop-color='%23fb923c'/%3E%3Cstop offset='1' stop-color='%23e11d48'/%3E%3C/linearGradient%3E%3C/defs%3E%3Crect width='64' height='64' rx='15' fill='url%28%23g%29'/%3E%3Crect x='12' y='16' width='40' height='32' rx='5' fill='none' stroke='white' stroke-width='4'/%3E%3Cpath d='M28 25 L40 32 L28 39 Z' fill='white'/%3E%3Cg fill='white'%3E%3Crect x='16' y='10' width='5' height='4' rx='1'/%3E%3Crect x='29' y='10' width='5' height='4' rx='1'/%3E%3Crect x='42' y='10' width='5' height='4' rx='1'/%3E%3Crect x='16' y='50' width='5' height='4' rx='1'/%3E%3Crect x='29' y='50' width='5' height='4' rx='1'/%3E%3Crect x='42' y='50' width='5' height='4' rx='1'/%3E%3C/g%3E%3C/svg%3E">
<style>
__THEME_CSS__
html,body{height:100%}
.app{display:flex;flex-direction:column;height:100vh}
.body{flex:1;min-height:0;display:grid;grid-template-columns:minmax(0,1fr) clamp(400px,34vw,560px)}
main{display:flex;flex-direction:column;padding:16px;min-width:0;min-height:0}
/* ---- video stage (always dark) */
.stage{position:relative;flex:none;width:100%;aspect-ratio:16/9;max-height:calc(100vh - var(--hdr) - 32px - 40px);
  background:var(--stage);border-radius:var(--r-lg);overflow:hidden;container-type:size;cursor:default;box-shadow:var(--sh-1);user-select:none}
/* fullscreen = this whole area (video + rail), so the chat stays on screen (chat.py: .fs / .fs-rail / .fs-float).
   The player box stays 16:9, as large as the column allows and centred (flex centring, no height:100% chain: WebKit
   left the picture at the top), so the controls sit on the picture instead of under a black band. */
.body.fs main{padding:0;min-height:0;height:100vh;display:flex;flex-direction:row;align-items:center;justify-content:center;overflow:hidden}
.body.fs #stage{border-radius:0;box-shadow:none;max-height:100vh;width:min(100%,calc(100vh*16/9))}
.body.fs .below,.body.fs .lists{display:none !important}
.stage video{position:absolute;inset:0;width:100%;height:100%;object-fit:contain;background:var(--stage);z-index:0}
/* both <video>s stay rendered, #va above #vb: the preloaded next clip already has its picture up, and the hand-off
   only fades #va in or out (.gone), so there is never a blank frame. The z-order itself never changes. */
#va{z-index:1}.stage #va.gone{opacity:0}
.stage .msg{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;
  color:var(--stage-mute);font-size:16px;pointer-events:none;z-index:2}
.cap{position:absolute;left:50%;bottom:5%;transform:translateX(-50%);width:84%;text-align:center;
  pointer-events:none;transition:bottom .2s ease;z-index:3;
  font-size:clamp(14px,2.4cqw,44px);font-weight:500;line-height:1.4}
.cap span{background:rgba(8,8,8,.75);color:#fff;padding:.1em .45em;border-radius:4px;
  -webkit-box-decoration-break:clone;box-decoration-break:clone}
.cap:empty{display:none}
.bigplay{position:absolute;left:50%;top:50%;width:76px;height:76px;margin:-38px 0 0 -38px;border-radius:50%;background:rgba(0,0,0,.5);
  backdrop-filter:blur(4px);pointer-events:none;z-index:3;transition:opacity .2s ease,transform .2s ease}
.bigplay::after{content:'';position:absolute;left:30px;top:22px;border-style:solid;border-width:16px 0 16px 26px;border-color:transparent transparent transparent #fff}
.bigplay.hide{opacity:0;transform:scale(1.25)}
.stage .msg:not(:empty)~.bigplay{display:none}   /* loading / no footage: the message, not a play button over it */
.stage:not(.idle) .cap{bottom:calc(72px + 3%)}
/* YouTube-style controls on the picture, the same look as the 成片 page (review_server.py #pvui): progress bar on top,
   then play + time + 在成片里 + clip line | speeds, volume, fullscreen, on a clear layer (no gradient) that lets clicks through
   to the picture. Shown on mouse movement and while paused; after 2.5 s of stillness while playing they fade and (in
   fullscreen) the cursor hides too — see fpPoke / tick. That fade is opt-in (?autohide): by default the bar stays up,
   because its green 在成片里 segments are what 素材 review reads (creator 2026-11-15).
   z-index 5: under the 框选 veil/box (chat.py, 6–7) so a box can be drawn right down to the bottom edge. */
#ui{position:absolute;left:0;right:0;bottom:0;z-index:5;padding:36px 12px 2px;display:none;color:#fff;pointer-events:none;
  transition:opacity .25s}   /* no gradient under the controls: the picture keeps its brightness (creator 12/07) */
#strip .tr{box-shadow:0 0 0 .5px rgba(0,0,0,.35),0 1px 3px rgba(0,0,0,.35)}
#ui button:not(.on){text-shadow:0 0 3px rgba(0,0,0,.85),0 1px 2px rgba(0,0,0,.8)}
#ui .gtime{color:#fff;text-shadow:0 0 3px rgba(0,0,0,.85),0 1px 2px rgba(0,0,0,.8)}
#ui>*{pointer-events:auto}
.stage.has #ui{display:block}
.stage.idle #ui{opacity:0}
.stage.idle #ui>*{pointer-events:none}
body.fpidle .body.fs main,body.fpidle .body.fs main *{cursor:none !important}
.body.fs #ui{padding:48px 18px 6px}
.body.fs .stage:not(.idle) .cap{bottom:calc(84px + 3%)}
/* the progress bar = the whole trip: one segment per clip (thin gaps, a white tick where a new shooting day starts),
   buffered part dim, played part bright, green = the parts used in the cut, playhead dot; question dots ride above.
   The 24 px strip is the hit area; the 4 px line grows on hover. Hover = storyboard thumbnail + time, click = jump,
   press and drag = scrub. */
#strip{position:relative;height:24px;cursor:pointer;touch-action:none}
#strip .tr{position:absolute;left:0;right:0;bottom:6px;height:4px;border-radius:2px;background:rgba(255,255,255,.26);overflow:hidden;
  transition:height .1s,bottom .1s}
#strip:hover .tr,#strip.drag .tr{bottom:4px;height:8px}
#strip .bf,#strip .pl{position:absolute;left:0;top:0;bottom:0;width:0}
#strip .bf{background:rgba(255,255,255,.22)}
#strip .pl{background:rgba(255,255,255,.92)}
#segs{position:absolute;inset:0;display:flex}
.seg{position:relative;height:100%;box-sizing:border-box;border-right:1px solid rgba(0,0,0,.7)}
.seg:last-child{border-right:0}
.seg.day0{border-left:2px solid #fff}
.seg.cur{background:rgba(255,255,255,.16)}
.seg .u{position:absolute;top:0;bottom:0;background:var(--used)}
body:not(.showuse) .seg .u,body:not(.showuse) .item .ub,body:not(.showuse) .legend{display:none}
#strip .ph{position:absolute;top:16px;width:0;height:0;pointer-events:none;z-index:2}
#strip .ph::before{content:'';position:absolute;left:-7px;top:-7px;width:14px;height:14px;border-radius:50%;background:#fff;
  box-shadow:0 0 0 1px rgba(0,0,0,.3);transform:scale(.55);transition:transform .1s}
#strip:hover .ph::before,#strip.drag .ph::before{transform:scale(1)}
/* hover tip: storyboard thumbnail of that moment + time/clip, like YouTube */
.hover{position:absolute;bottom:28px;transform:translateX(-50%);color:#fff;z-index:5;
  font-size:12px;white-space:nowrap;pointer-events:none;display:none;flex-direction:column;align-items:center;gap:5px;font-variant-numeric:tabular-nums}
.hover .im{border:2px solid #fff;border-radius:7px;background-color:#000;background-repeat:no-repeat;box-shadow:0 2px 10px rgba(0,0,0,.5)}
.hover .tx{background:rgba(20,20,20,.92);padding:3px 8px;border-radius:6px;font-weight:600}
.qms{position:absolute;left:0;right:0;top:0;height:0;z-index:3}
.qm{position:absolute;top:0;width:0;height:0;margin-left:-6px;border-left:6px solid transparent;border-right:6px solid transparent;
  border-top:9px solid var(--q);cursor:pointer}
.qm.done{border-top-color:var(--used)}
#stage .qm{top:1px;box-shadow:0 0 0 1.5px rgba(0,0,0,.55)}
/* the control row under the progress bar */
#ctl{display:flex;align-items:center;gap:2px;height:40px;min-width:0}
#ctl .spacer{flex:1;min-width:6px}
#ui button{border:0;background:transparent;color:#fff;padding:0;box-shadow:none}
#ctl>button,#vol>button{width:36px;height:36px;flex:none;border-radius:8px;display:inline-grid;place-items:center;filter:drop-shadow(0 1px 1px rgba(0,0,0,.45))}
#ctl>button:hover,#vol>button:hover{background:rgba(255,255,255,.16)}
#ctl svg{width:20px;height:20px;display:block}
.gtime{margin:0 10px 0 6px;font-size:13px;color:rgba(255,255,255,.82);font-variant-numeric:tabular-nums;white-space:nowrap;text-shadow:0 1px 2px rgba(0,0,0,.6)}
.gtime b{color:#fff;font-weight:600}
.inlamp{display:inline-flex;align-items:center;gap:6px;height:24px;flex:none;padding:0 10px 0 8px;margin-right:10px;border-radius:12px;font-size:12px;font-weight:600;
  white-space:nowrap;background:rgba(255,255,255,.1);color:rgba(255,255,255,.75);border:1px solid rgba(255,255,255,.16);transition:all .15s}
.inlamp i{width:10px;height:10px;border-radius:50%;background:transparent;border:2px solid rgba(255,255,255,.45);transition:all .15s}
.inlamp.on{background:rgba(34,197,94,.2);color:#86efac;border-color:rgba(74,222,128,.55)}
.inlamp.on i{background:#4ade80;border-color:#4ade80;box-shadow:0 0 10px #4ade80}
.inlamp.off-edl{display:none}
.info{font-size:12px;color:rgba(255,255,255,.7);font-variant-numeric:tabular-nums;text-shadow:0 1px 2px rgba(0,0,0,.6);
  white-space:nowrap;overflow:hidden;text-overflow:ellipsis;min-width:0}
.speeds{display:flex;flex:none;gap:2px;padding:2px;border-radius:8px;background:rgba(255,255,255,.14);margin-right:6px}
#ui .speeds button{height:24px;padding:0 9px;border-radius:6px;color:rgba(255,255,255,.85);font-size:12px;font-weight:600;font-variant-numeric:tabular-nums}
#ui .speeds button:hover{background:rgba(255,255,255,.14)}
#ui .speeds button.on{background:#fff;color:#111}
/* volume: the slider slides out next to the speaker on hover, like YouTube */
#vol{display:flex;align-items:center;flex:none}
#volS{position:relative;width:0;height:36px;overflow:hidden;cursor:pointer;touch-action:none;transition:width .15s}
#vol:hover #volS,#volS.drag{width:76px}
#volS::before,#volS i{content:'';position:absolute;left:8px;top:16.5px;height:3px;border-radius:2px}
#volS::before{right:8px;background:rgba(255,255,255,.3)}
#volS i{width:0;background:#fff}
#volS i::after{content:'';position:absolute;right:-6px;top:-4.5px;width:12px;height:12px;border-radius:50%;background:#fff}
/* ---- row under the stage: legend, toggle, shortcuts */
.below{display:flex;align-items:center;gap:16px;color:var(--text-3);font-size:13px;margin-top:10px;min-height:28px}
.spacer{flex:1}
.legend{display:flex;gap:14px;align-items:center;white-space:nowrap;font-variant-numeric:tabular-nums}
.legend b{color:var(--text);font-weight:600}
.sw{display:inline-block;width:10px;height:10px;border-radius:3px;vertical-align:-1px;margin-right:6px}
.tog{display:inline-flex;align-items:center;gap:8px;cursor:pointer;user-select:none;white-space:nowrap;color:var(--text-2)}
.tog input{position:absolute;opacity:0;width:0;height:0}
.tog .knob{width:28px;height:16px;border-radius:999px;background:var(--line-2);position:relative;transition:background .15s;flex:none}
.tog .knob::after{content:'';position:absolute;left:2px;top:2px;width:12px;height:12px;border-radius:50%;background:#fff;box-shadow:0 1px 2px rgba(0,0,0,.2);transition:transform .15s}
.tog input:checked+.knob{background:var(--used)}
.tog input:checked+.knob::after{transform:translateX(12px)}
.keys{position:relative}
.keys>button{font-size:13px;padding:3px 10px;color:var(--text-2)}
.keypop{display:none;position:absolute;right:0;bottom:calc(100% + 8px);z-index:20;width:300px;padding:10px 12px;
  background:var(--surface);border:1px solid var(--line);border-radius:var(--r);box-shadow:var(--sh-2);color:var(--text-2);font-size:13px}
.keys:hover .keypop,.keys.open .keypop{display:block}
.keypop div{display:flex;justify-content:space-between;align-items:center;padding:3px 0}
/* ---- right rail */
.rail{display:flex;flex-direction:column;gap:12px;padding:16px 16px 16px 0;min-height:0}
#qcard .qa-card{margin:0;box-shadow:var(--sh-1)}
.lists{flex:0 1 auto;max-height:34vh;min-height:0;display:flex;flex-direction:column;overflow:hidden}
.lists.closed{flex:0 0 auto}.lists.closed .pane{display:none}.lists.closed .tabs{border-bottom:0;padding-bottom:6px}
#listTog{margin-left:auto;color:var(--text-3);font-weight:400}
.tabs{display:flex;gap:2px;padding:6px 6px 0;border-bottom:1px solid var(--line);flex:none}
.tab{border:0;background:transparent;border-radius:var(--r-sm) var(--r-sm) 0 0;padding:6px 12px 8px;font-size:13px;font-weight:500;color:var(--text-3);
  position:relative}
.tab:hover{background:transparent;color:var(--text)}
.tab.on{color:var(--text)}
.tab.on::after{content:'';position:absolute;left:12px;right:12px;bottom:-1px;height:2px;border-radius:2px;background:var(--accent)}
.tab .n{color:var(--text-3);font-weight:400;margin-left:2px;font-variant-numeric:tabular-nums}
.tab .n.open{color:var(--q-ink);font-weight:500}
body:not(.hasq) #qtab{display:none}
.pane{flex:1;min-height:0;overflow-y:auto}
.pane[hidden]{display:none}
#qpanel{padding:8px}
#chatDock{flex:1 1 auto;min-height:360px;overflow:hidden}
#chatDock.min{flex:0 0 auto;min-height:0}
.rail:has(#chatDock.min) .lists:not(.closed){flex:1 1 auto;max-height:none}
#chatDock #cb{border:0;border-radius:0}

.dayhead{padding:8px 12px 6px;background:var(--surface);color:var(--text-2);font-size:12px;font-weight:600;
  border-bottom:1px solid var(--line);position:sticky;top:0;z-index:1}
.item{display:grid;grid-template-columns:88px 1fr;gap:10px;padding:8px 12px;border-bottom:1px solid var(--surface-3);cursor:pointer;position:relative}
.item:hover{background:var(--surface-2)}
.item.cur{background:var(--accent-soft)}
.item.cur::before{content:'';position:absolute;left:0;top:8px;bottom:8px;width:3px;border-radius:0 3px 3px 0;background:var(--accent)}
.item img{width:88px;height:50px;object-fit:cover;border-radius:6px;background:var(--surface-3);display:block}
.item .t{display:flex;gap:6px;align-items:baseline;font-size:13px}
.item .t b{font-weight:600}
.item .t .m{color:var(--text-3);font-size:12px;font-variant-numeric:tabular-nums}
.item .ub{position:relative;height:4px;background:var(--unused);border-radius:2px;margin:5px 0;overflow:hidden}
.item .ub.noedl{background:var(--surface-3)}
.item .ub i{position:absolute;top:0;bottom:0;background:var(--used)}
.item .first{color:var(--text-3);font-size:12px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.item .first .none{color:var(--faint)}
__QA_CSS__
</style></head><body>
<div class="app">
<header class="hdr">
  <span class="kind">原片预览</span><span class="sep"></span><span class="pname">__TITLE__</span>
  <span class="meta" id="hmeta"></span><span class="sp"></span><span class="meta" id="est"></span>
</header>
<div class="body" data-fsroot>
<main>
  <div class="stage" id="stage">
    <video id="va" playsinline preload="auto"></video>
    <video id="vb" playsinline preload="auto" muted></video>
    <div class="msg" id="msg">加载中…</div>
    <div class="bigplay" id="bigplay"></div>
    <div class="cap" id="cap"></div>
    <div id="ui">
      <div id="strip"><div class="tr"><div class="bf" id="bf"></div><div class="pl" id="pl"></div><div id="segs"></div></div>
        <div class="ph" id="ph"></div><div class="qms" id="qms"></div>
        <div class="hover" id="hover"><div class="im"></div><div class="tx"></div></div></div>
      <div id="ctl">
        <button id="play" title="播放 / 暂停（空格）"></button>
        <span class="gtime" id="gtime"></span>
        <div class="inlamp" id="inlamp" title="这一帧有没有用在成片里"><i></i><span>未用</span></div>
        <div class="info" id="info"></div>
        <span class="spacer"></span>
        <div class="speeds" id="speeds" title="速度（数字键 1–5）"></div>
        <span id="vol"><button id="mute"></button><span id="volS" title="音量"><i></i></span></span>
        <button id="fs" title="全屏（F）"></button>
      </div>
    </div>
  </div>
  <div class="below">
    <span class="legend" id="legend"></span>
    <label class="tog" title="在进度条和片段列表里标出用在成片里的部分"><input type="checkbox" id="showuse"><span class="knob"></span>标出成片用到的部分</label>
    <span class="spacer"></span>
    <div class="keys" id="keys"><button class="ghost" id="keysBtn"><svg width="15" height="15" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.4" style="vertical-align:-3px;margin-right:5px"><rect x="1.5" y="4" width="13" height="8.5" rx="1.8"/><path d="M4 6.7h.01M6.3 6.7h.01M8.6 6.7h.01M10.9 6.7h.01M5 9.6h6" stroke-linecap="round" stroke-width="1.6"/></svg>快捷键</button><div class="keypop">
      <div><span>播放 / 暂停</span><span><kbd>空格</kbd></span></div>
      <div><span>快退 / 快进 5 秒</span><span><kbd>←</kbd><kbd>→</kbd></span></div>
      <div><span>上一段 / 下一段</span><span><kbd>↑</kbd><kbd>↓</kbd></span></div>
      <div><span>切换速度 1x–3x</span><span><kbd>1</kbd>–<kbd>5</kbd></span></div>
      <div><span>静音</span><span><kbd>M</kbd></span></div>
      <div><span>全屏（右边留着聊天）</span><span><kbd>F</kbd></span></div>
      <div><span>全屏时聊天：右边 / 悬浮</span><span><kbd>C</kbd></span></div>
      <div><span>倒退 / 暂停 / 前进（再按加速）</span><span><kbd>J</kbd><kbd>K</kbd><kbd>L</kbd></span></div>
      <div><span>上一帧 / 下一帧</span><span><kbd>,</kbd><kbd>.</kbd></span></div>
      <div><span>写评论（不全屏时）</span><span><kbd>C</kbd></span></div>
      <div><span>跳到任意位置 / 拖着找</span><span>点 / 拖进度条</span></div>
    </div></div>
  </div>
</main>
<aside class="rail" data-fsrail>
  <div id="qcard"></div>
  <div class="panel lists closed" id="lists">
    <div class="tabs"><button class="tab on" data-tab="list">片段<span class="n" id="count"></span></button><button class="tab" data-tab="qpanel" id="qtab">问题<span class="n" id="qcount"></span></button><button class="tab" id="listTog" title="片段列表默认收起，聊天框更大">展开 ▾</button></div>
    <div class="pane scroll" id="list"></div>
    <div class="pane scroll" id="qpanel" hidden></div>
  </div>
  <div id="chatDock" class="panel"></div>
</aside>
</div>
</div>
<script>
const SPEEDS=[1,1.25,1.5,2,3];
const PNAME=document.title.replace(/ · 原片预览$/,'');
let clips=[], starts=[], total=0, idx=0, used={}, hasEdl=false, speed=2;
const srtCache={};
const $=id=>document.getElementById(id);
// same icons as the 成片 page (review_server.py)
const IC={play:'<svg width="16" height="16" viewBox="0 0 16 16" fill="currentColor"><path d="M4.5 2.8v10.4c0 .5.5.8.9.5l8-5.2a.6.6 0 0 0 0-1l-8-5.2c-.4-.3-.9 0-.9.5z"/></svg>',
  pause:'<svg width="16" height="16" viewBox="0 0 16 16" fill="currentColor"><rect x="3.5" y="2.5" width="3" height="11" rx="1"/><rect x="9.5" y="2.5" width="3" height="11" rx="1"/></svg>',
  vol:'<svg width="17" height="17" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M2.5 6v4h2.5l3.5 3V3L5 6z" fill="currentColor"/><path d="M11 5.5a3.5 3.5 0 0 1 0 5M12.8 3.8a6 6 0 0 1 0 8.4"/></svg>',
  mute:'<svg width="17" height="17" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M2.5 6v4h2.5l3.5 3V3L5 6z" fill="currentColor"/><path d="M11 6l3.5 4M14.5 6L11 10"/></svg>',
  fs:'<svg width="22" height="22" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round"><path d="M2.5 6V2.5H6M10 2.5h3.5V6M13.5 10v3.5H10M6 13.5H2.5V10"/></svg>',
  fsx:'<svg width="22" height="22" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round"><path d="M6 2.5V6H2.5M13.5 6H10V2.5M10 13.5V10h3.5M2.5 10H6v3.5"/></svg>'};
// icons only change when their state does (the tick runs every frame)
function setIcon(b,k,title){if(b.dataset.i!==k){b.dataset.i=k;b.innerHTML=IC[k]}if(title&&b.title!==title)b.title=title}
function playUI(p){setIcon($('play'),p?'pause':'play')}
function fsUI(){const f=!!(window.cbFs&&cbFs.active());setIcon($('fs'),f?'fsx':'fs',f?'退出全屏（F / Esc）':'全屏，右边留着聊天（F）')}
playUI(false);fsUI();
let cur=$('va'), nxt=$('vb'), nxtIdx=-1;
try{const s=parseFloat(localStorage.getItem('fp_speed'));if(SPEEDS.includes(s))speed=s}catch(e){}

function fmt(t){t=Math.max(0,Math.round(t));const h=Math.floor(t/3600),m=Math.floor(t%3600/60),s=t%60;
  return (h?h+':'+String(m).padStart(2,'0'):m)+':'+String(s).padStart(2,'0')}
function esc(s){return String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]))}

function setSpeed(s){speed=s;cur.playbackRate=s;nxt.playbackRate=s;
  try{localStorage.setItem('fp_speed',String(s))}catch(e){}
  document.querySelectorAll('#speeds button').forEach(b=>b.classList.toggle('on',+b.dataset.s===s));
  updEst()}
function updEst(){
  if(!total){$('est').textContent='';return}
  const left=total-(starts[idx]||0)-(cur.currentTime||0);
  $('est').textContent=`全部看完约 ${Math.max(1,Math.round(total/speed/60))} 分钟 @${speed}x · 剩下约 ${Math.max(0,Math.round(left/speed/60))} 分钟`}

function srt(clip){
  if(!srtCache[clip])srtCache[clip]=fetch('/api/srt/'+encodeURIComponent(clip)).then(r=>r.ok?r.json():[]).catch(()=>[]);
  return srtCache[clip]}

function prepare(v,i){v.src='/clip/'+encodeURIComponent(clips[i].clip);v.playbackRate=speed;v.load()}

function preloadNext(){
  const n=idx+1;
  if(n>=clips.length||nxtIdx===n)return;
  nxtIdx=n;nxtGo=false;hand++;nxt.muted=true;prepare(nxt,n);srt(clips[n].clip)}

function show(i,t,autoplay){
  i=Math.max(0,Math.min(clips.length-1,i));
  const wasPlaying=autoplay!==undefined?autoplay:!cur.paused;let swapped=false;
  if(i===nxtIdx&&i!==idx&&nxt.getAttribute('src')){   // swap in the preloaded element: no gap
    const old=cur,rolled=nxtGo;cur=nxt;nxt=old;nxtGo=false;
    // the old clip is left to run out by itself when it's that close to its end: in WebKit a pause() (or load()) on
    // one <video> freezes the other one for ~100 ms, which was the remaining hitch right after every hand-off.
    // After a rolling hand-off it always runs out (it has < lead left), so its last words aren't cut either.
    if(!rolled&&!old.ended&&!((old.duration-old.currentTime)/speed<0.15)){swapping=true;old.pause();swapping=false}
    if(cur.muted!==old.muted)cur.muted=old.muted;  // carry the sound settings over; the preload ran muted
    if(cur.volume!==old.volume)cur.volume=old.volume;
    if(wasPlaying&&cur.paused)cur.play().catch(()=>{});   // start it before anything else, in the same frame as the flip
    $('va').classList.toggle('gone',cur!==$('va'));
    nxtIdx=-1;swapped=true;
  }else if(i!==idx||!cur.getAttribute('src')){prepare(cur,i)}
  idx=i;if(cur.playbackRate!==speed)cur.playbackRate=speed;   // untouched if already right: WebKit hiccups on any rate write
  // no seek when it's already there: re-seeking the preloaded clip to 0 made the decoder start over (a stall)
  const seek=()=>{if(t==null)return;const to=Math.min(t,Math.max(0,(clips[i].dur||0)-0.05));
    if(Math.abs(cur.currentTime-to)>0.01)cur.currentTime=to};
  if(cur.readyState>=1)seek();else cur.addEventListener('loadedmetadata',seek,{once:true});
  if(wasPlaying&&cur.paused)cur.play().catch(()=>{});
  $('msg').textContent='';
  markCurrent();srt(clips[i].clip);
  // after a hand-off, load the clip after next a moment later: starting a second decoder right as the new clip
  // starts rolling made WebKit drop ~100 ms of it. The old element just sits underneath until then.
  clearTimeout(preT);if(swapped)preT=setTimeout(preloadNext,700);else preloadNext()}
let preT=0;

function markCurrent(){
  document.querySelectorAll('.item.cur,.seg.cur').forEach(e=>e.classList.remove('cur'));
  const it=items()[idx],sg=$('segs').children[idx];
  if(it){it.classList.add('cur');it.scrollIntoView({block:'nearest',behavior:'smooth'})}
  if(sg)sg.classList.add('cur')}

function onEnded(e){if(e.target!==cur)return;
  if(idx+1<clips.length)show(idx+1,nxtGo?null:0,true)}   // already rolling: don't rewind it
// Gapless hand-off (creator, 2026-11-10: 每个 clip 之间都有一个很短的闪顿). Waiting for 'ended' and then calling
// play() froze the last frame: 'ended' comes late, and a <video> needs a while after play() before its picture moves
// (~70 ms in Chrome, ~250 ms in the app's WebKit). So the preloaded next clip starts (muted, underneath) `lead` before
// this one ends and takes over once it is ROLL s in (its first frames stutter while the decoder warms up), or when this
// one ends, whichever comes first. `lead` is re-learnt at every hand-off; 'ended' stays the fallback (no rAF while the
// page is hidden). The rolling clip plays with sound from its first sample, and the old one runs out with its own, so
// for up to `lead` both are heard: muting the roll cost ~0.1–0.3 s at the start of every clip (creator 2026-11-15:
// 「每一个 clip 播放的时候，好像开头都有 0.2 秒的声音被掐掉了」). Two audible <video>s do play together in the app's
// WKWebView (checked with a WKWebView harness, 11/15); a stall seen that day is covered by the watchdog below.
let lead=0.3;      // s of real time
const ROLL=0.1;    // s of the next clip played underneath before it takes over
let nxtGo=false, hand=0;   // the next clip is already rolling underneath; id of the current attempt
function handoff(){
  if(nxtIdx!==idx+1||nxt.readyState<2)return;
  const d=cur.duration;if(!d||!isFinite(d))return;
  const run=!cur.seeking&&(!cur.paused||cur.ended)&&(d-cur.currentTime)/speed<=lead;
  if(run&&!nxtGo){nxtGo=true;if(nxt.playbackRate!==speed)nxt.playbackRate=speed;
    if(nxt.volume!==cur.volume)nxt.volume=cur.volume;if(nxt.muted!==cur.muted)nxt.muted=cur.muted;
    nxt.play().catch(()=>{});
    const v=nxt,id=++hand,t0=performance.now();
    if(v.requestVideoFrameCallback){const go=(now,m)=>{if(id!==hand)return;
      if(m.mediaTime>=ROLL){lead=Math.min(0.8,Math.max(0.1,(now-t0)/1000+0.02));if(nxtGo&&v===nxt)show(idx+1,null,true);return}
      v.requestVideoFrameCallback(go)};v.requestVideoFrameCallback(go)}}
  else if(!run&&nxtGo&&!cur.ended){nxtGo=false;hand++;nxt.pause();nxt.muted=true;nxt.currentTime=0}   // paused / sought back: rewind it
  else if(nxtGo&&!nxt.requestVideoFrameCallback&&nxt.currentTime>=ROLL)show(idx+1,null,true)}

[$('va'),$('vb')].forEach(v=>{
  v.addEventListener('ended',onEnded);
  // play / pause icon, controls, big ▶: all follow `cur` in tick() (the two elements swap roles)
  v.addEventListener('ratechange',()=>{if(v.playbackRate!==speed)v.playbackRate=speed});
  // a clip that can't play must not stall the whole trip: say so, then move on to the next one
  v.addEventListener('error',()=>{if(v!==cur||!v.getAttribute('src'))return;
    $('msg').textContent='这段播放失败（文件坏了或编码不支持），1.5 秒后跳到下一段';
    const i=idx;if(i+1<clips.length)setTimeout(()=>{if(v===cur&&idx===i)show(i+1,0,true)},1500)});
});

function toggle(){if(cur.paused)cur.play().catch(()=>{});else cur.pause()}
// YouTube-style big ▶ in the middle while paused (both <video> elements swap roles, so poll)
setInterval(()=>{const b=document.getElementById('bigplay');if(b)b.classList.toggle('hide',!cur.paused||nxtGo)},150);
function seekBy(d){const t=cur.currentTime+d;
  if(t<0&&idx>0){show(idx-1,Math.max(0,clips[idx-1].dur+t))}
  else if(t>=(clips[idx].dur||1e9)&&idx+1<clips.length){show(idx+1,t-clips[idx].dur)}
  else cur.currentTime=Math.max(0,t)}
function jumpGlobal(g){let i=0;while(i+1<clips.length&&starts[i+1]<=g)i++;show(i,g-starts[i])}

function items(){return $('list').querySelectorAll('.item')}
function renderUsage(){
  const segs=$('segs').children,its=items();
  clips.forEach((c,i)=>{
    const rs=used[c.clip]||[],d=c.dur||1;
    const html=rs.map(([a,b])=>`<i class="u" style="left:${a/d*100}%;width:${Math.max(.3,(b-a)/d*100)}%"></i>`).join('');
    if(segs[i]){segs[i].innerHTML=html.replace(/<i class="u"/g,'<div class="u"').replace(/<\/i>/g,'</div>');segs[i].classList.toggle('noedl',!hasEdl)}
    const ub=its[i]&&its[i].querySelector('.ub');
    if(ub){ub.innerHTML=html;ub.classList.toggle('noedl',!hasEdl)}
  });
  if(hasEdl){
    const u=clips.reduce((s,c)=>s+(used[c.clip]||[]).reduce((x,[a,b])=>x+Math.min(b,c.dur)-a,0),0);
    $('legend').innerHTML=`<span title="绿色 = 用在成片里"><i class="sw" style="background:var(--used)"></i>用在成片 <b>${fmt(u)}</b> / ${fmt(total)}</span>
      <span title="灰色 = 没用上"><i class="sw" style="background:var(--unused)"></i>没用上</span>`;
  }else $('legend').textContent='还没有剪辑方案（edl.json），剪好后这里会标出用上的部分';
}
async function loadUsage(){
  try{const r=await (await fetch('/api/usage')).json();hasEdl=r.has_edl;used=r.used;renderUsage()}catch(e){}}

function build(){
  starts=[];total=0;clips.forEach(c=>{starts.push(total);total+=c.dur||0});
  $('count').textContent=clips.length;
  $('hmeta').innerHTML=`<b>${clips.length}</b> 段 · 共 <b>${fmt(total)}</b>`;
  $('segs').innerHTML=clips.map((c,i)=>`<div class="seg${i&&c.day!==clips[i-1].day?' day0':''}" style="width:${(c.dur||0)/total*100}%"></div>`).join('');
  $('list').innerHTML=clips.map((c,i)=>(i===0||c.day!==clips[i-1].day?`<div class="dayhead">第${c.day}天</div>`:'')+`<div class="item" data-i="${i}" title="相机时钟 ${esc(c.clock)}（可能不准）">
    <img loading="lazy" data-src="/thumb/${encodeURIComponent(c.clip)}" alt="">
    <div style="min-width:0"><div class="t"><b>${esc(c.clip)}</b><span class="m">${esc(c.when.replace(/^第\d+天 · /,''))} · ${fmt(c.dur)}</span></div>
    <div class="ub"></div><div class="first">${c.first?esc(c.first):'<span class="none">（无字幕）</span>'}</div></div></div>`).join('');
  $('list').querySelectorAll('.item').forEach(el=>el.onclick=()=>show(+el.dataset.i,0,true));
  const io=new IntersectionObserver(es=>es.forEach(e=>{if(e.isIntersecting){const im=e.target;im.src=im.dataset.src;io.unobserve(im)}}),{root:$('list'),rootMargin:'300px'});
  $('list').querySelectorAll('img').forEach(im=>io.observe(im));
  $('speeds').innerHTML=SPEEDS.map(s=>`<button data-s="${s}">${s}×</button>`).join('');
  $('speeds').querySelectorAll('button').forEach(b=>b.onclick=()=>setSpeed(+b.dataset.s));
}

const strip=$('strip');
let scrub=null;   // the trip time under the pointer while dragging the bar (the bar follows it at once)
function tlAt(e){const r=strip.getBoundingClientRect();return Math.max(0,Math.min(1,(e.clientX-r.left)/r.width))*total}
// press = jump there, drag = scrub (the bar follows the pointer at once, the video seeks at most every 80 ms: a seek
// into another clip loads it), release = the exact spot. Pointer capture keeps the drag going off the bar and the picture.
(function(){let drag=false,last=0;
  strip.addEventListener('pointerdown',e=>{if(e.button||!total||e.target.closest('.qm'))return;
    drag=true;strip.classList.add('drag');strip.setPointerCapture(e.pointerId);scrub=tlAt(e);jumpGlobal(scrub);last=performance.now();
    hoverAt(e.clientX);e.preventDefault()});
  strip.addEventListener('pointermove',e=>{if(!drag)return;scrub=tlAt(e);fpPoke();
    const now=performance.now();if(now-last<80)return;last=now;jumpGlobal(scrub)});
  const end=e=>{if(!drag)return;drag=false;strip.classList.remove('drag');jumpGlobal(tlAt(e));scrub=null;fpPoke();
    const r=strip.getBoundingClientRect();
    if(e.pointerType!=='mouse'||e.clientY<r.top-4||e.clientY>r.bottom+4){hovX=null;$('hover').style.display='none'}};
  strip.addEventListener('pointerup',end);strip.addEventListener('pointercancel',end)})();
// hover/drag on the timeline: thumbnail of that moment from the clip's storyboard (made in the background on
// first hover/play; until it's ready only the time shows) — creator, 2026-10-21
const SBC={};let hovX=null;
function sbUrl(j,f){return j.base+f+'?k='+encodeURIComponent(j.key)}
function sbGet(c){const s=SBC[c]||(SBC[c]={});
  if(s.j||s.busy||Date.now()<(s.next||0))return s.j||null;
  s.busy=true;
  fetch('/api/storyboard/'+encodeURIComponent(c)).then(r=>r.json()).then(j=>{s.busy=false;
    if(j.ready){s.j=j;j.sheets.forEach(f=>{new Image().src=sbUrl(j,f)});if(hovX!=null)hoverAt(hovX)}
    else s.next=Date.now()+(j.state==='error'?60000:2500)}).catch(()=>{s.busy=false;s.next=Date.now()+5000});
  return null}
function hoverAt(cx){
  if(!clips.length)return;hovX=cx;
  const r=strip.getBoundingClientRect(),g=Math.max(0,Math.min(1,(cx-r.left)/r.width))*total;let i=0;while(i+1<clips.length&&starts[i+1]<=g)i++;
  const c=clips[i],j=sbGet(c.clip),h=$('hover'),im=h.firstElementChild;
  if(j){const k=Math.max(0,Math.min(j.count-1,Math.floor((g-starts[i])/j.interval))),per=j.cols*j.rows,n=k%per;
    im.style.display='block';im.style.width=j.w+'px';im.style.height=j.h+'px';
    im.style.backgroundImage=`url("${sbUrl(j,j.sheets[Math.floor(k/per)])}")`;
    im.style.backgroundPosition=`${-(n%j.cols)*j.w}px ${-Math.floor(n/j.cols)*j.h}px`}
  else im.style.display='none';
  h.lastElementChild.textContent=`${fmt(g)} · ${c.clip} ${c.when}`;
  h.style.display='flex';const w=h.offsetWidth,R=strip.getBoundingClientRect();
  h.style.left=Math.max(w/2,Math.min(R.width-w/2,cx-R.left))+'px'}
strip.addEventListener('pointermove',e=>hoverAt(e.clientX));
strip.addEventListener('pointerleave',e=>{if(!strip.classList.contains('drag')){hovX=null;$('hover').style.display='none'}});
$('play').onclick=toggle;
const stage=$('stage'),ui=$('ui');
stage.addEventListener('click',toggle);   // the gradient lets clicks through; the bar and buttons stop them below
stage.addEventListener('dblclick',e=>{if(!ui.contains(e.target))toggleFs()});
ui.addEventListener('click',e=>e.stopPropagation());
ui.addEventListener('dblclick',e=>e.stopPropagation());
// Controls show on mouse movement over the player (in fullscreen: anywhere on the video side) and while paused; after
// 2.5 s of stillness while playing they fade, unless the pointer rests on them or a scrub is going on (tick sets
// .stage.idle, and body.fpidle hides the cursor in fullscreen). A clip hand-off never touches this, so the bar doesn't
// fold mid-click when the next clip starts. The bar stays up unless ?autohide: 素材 review reads its green 在成片里
// segments all the time (creator 2026-11-15: 「这个是我要看哪些在成片里、哪些不在的」). The 成片 player still fades.
const PIN=!new URLSearchParams(location.search).has('autohide');
let actT=0, act=false, swapping=false;   // mouse moved in the last 2.5 s; clip hand-off in progress
function fpPoke(){act=true;clearTimeout(actT);actT=setTimeout(()=>{act=false},2500)}
function fpRest(){clearTimeout(actT);act=false}
const fsOn=()=>!!(window.cbFs&&window.cbFs.active());
document.addEventListener('mousemove',e=>{const t=e.target;if(!(t instanceof Element))return;
  if(t.closest('#stage')||(fsOn()&&t.closest('main')))fpPoke()});
['mousedown','touchstart','wheel'].forEach(ev=>stage.addEventListener(ev,fpPoke,{passive:true,capture:true}));
stage.addEventListener('mouseleave',()=>{if(!fsOn())fpRest()});
document.querySelector('main').addEventListener('mouseleave',()=>{if(fsOn())fpRest()});
function toggleFs(){window.cbFs.toggle()}   // fullscreen = video + chat rail (chat.py)
$('fs').onclick=toggleFs;
// volume: the speaker toggles mute, the slider beside it (press and drag) sets the level; 0 = muted.
// Set on `cur` only: the hand-off carries muted / volume over to the next clip (show()).
$('mute').onclick=()=>{if(cur.muted||!cur.volume){cur.muted=false;if(!cur.volume)cur.volume=1}else cur.muted=true};
(function(){const s=$('volS');let on=false;
  const set=e=>{const r=s.getBoundingClientRect(),x=Math.max(0,Math.min(1,(e.clientX-r.left-8)/(r.width-16)));
    cur.volume=Math.round(x*100)/100;cur.muted=x===0};
  s.addEventListener('pointerdown',e=>{if(e.button)return;on=true;s.classList.add('drag');s.setPointerCapture(e.pointerId);set(e);e.preventDefault()});
  s.addEventListener('pointermove',e=>{if(on)set(e)});
  const end=()=>{on=false;s.classList.remove('drag')};s.addEventListener('pointerup',end);s.addEventListener('pointercancel',end)})();
// don't let a focused button also react to Space/keys
document.addEventListener('mouseup',()=>{const a=document.activeElement;if(a&&a.tagName==='BUTTON')a.blur()});
window.addEventListener('cbfs',fsUI);
// shortcuts popover (also opens on hover) and the rail tabs
$('keysBtn').onclick=e=>{e.stopPropagation();$('keys').classList.toggle('open')};
document.addEventListener('click',e=>{if(!$('keys').contains(e.target))$('keys').classList.remove('open')});
$('keys').addEventListener('mouseleave',()=>$('keys').classList.remove('open'));
document.addEventListener('keydown',e=>{if(e.key==='Escape')$('keys').classList.remove('open')});
function setTab(t){document.querySelectorAll('.tab[data-tab]').forEach(b=>b.classList.toggle('on',b.dataset.tab===t));
  ['list','qpanel'].forEach(id=>$(id).hidden=id!==t);try{localStorage.setItem('fp_tab',t)}catch(e){}
  if(t==='list')markCurrent()}
document.querySelectorAll('.tab[data-tab]').forEach(b=>b.onclick=()=>setTab(b.dataset.tab));

// Buttons never keep keyboard focus from a mouse click, and Space is swallowed on keyup too —
// browsers "click" a focused button on Space *keyup*, so blocking keydown alone isn't enough
// (Space after clicking fullscreen used to exit fullscreen instead of pausing).
document.addEventListener('mousedown',e=>{if(e.target.closest&&e.target.closest('button'))e.preventDefault()},true);
document.addEventListener('keyup',e=>{if(e.code==='Space'&&!/INPUT|SELECT|TEXTAREA/.test(e.target.tagName))e.preventDefault()},true);
document.addEventListener('keydown',e=>{
  if(e.metaKey||e.ctrlKey||e.altKey||!clips.length)return;
  if(e.target.closest&&e.target.closest('textarea,input[type=text]'))return;  // typing an answer
  const k=e.key;
  if(k===' '){toggle()}
  else if(k==='ArrowLeft'){seekBy(-5);fpPoke()}
  else if(k==='ArrowRight'){seekBy(5);fpPoke()}
  else if(k==='ArrowUp'){show(idx-1,0);fpPoke()}
  else if(k==='ArrowDown'){show(idx+1,0);fpPoke()}
  else if(k>='1'&&k<='5'){setSpeed(SPEEDS[+k-1]);fpPoke()}  // show the bar so the new speed is visible
  else if(k==='m'||k==='M'){cur.muted=!cur.muted;fpPoke()}   // M = mute, like YouTube
  else if(k==='f'||k==='F')toggleFs();
  else return;
  e.preventDefault();e.stopPropagation()},true);

let lastCapKey='';
// Stall watchdog (creator 2026-11-15: 「播放器又卡住了」 at 126 0250 → 0251, heavy CPU load from renders): if the playing
// clip stops advancing for 2 s, nudge play(); after 4 s step past the frozen frame, or on to the next clip near the end.
let wdT=-1,wdAt=0;
setInterval(()=>{
  if(!clips.length||cur.paused||cur.seeking||scrub!=null){wdAt=0;return}
  const t=cur.currentTime;if(t!==wdT||!wdAt){wdT=t;wdAt=performance.now();return}
  const st=performance.now()-wdAt;
  if(st>2000&&st<2600)cur.play().catch(()=>{});
  else if(st>4000){wdAt=performance.now();
    if(cur.ended||(cur.duration||0)-t<0.6){if(idx+1<clips.length)show(idx+1,0,true)}
    else{cur.currentTime=t+0.05;cur.play().catch(()=>{})}}},500);

function tick(){
  if(clips.length){
    const c=clips[idx],t=cur.currentTime||0,g=starts[idx]+t,gs=scrub!=null?scrub:g;
    // the bar: played part / playhead follow the pointer while scrubbing; buffered = the current clip's buffer ahead
    const pc=Math.min(100,gs/total*100);
    $('ph').style.left=pc+'%';$('pl').style.width=pc+'%';
    let bf=0;try{for(let k=0;k<cur.buffered.length;k++)if(cur.buffered.start(k)<=t+0.5)bf=Math.max(bf,cur.buffered.end(k))}catch(e){}
    $('bf').style.width=Math.min(100,(starts[idx]+bf)/total*100)+'%';
    const gt=`<b>${fmt(gs)}</b> / ${fmt(total)}`;   // YouTube-style: whole trip
    if($('gtime').dataset.t!==gt){$('gtime').dataset.t=gt;$('gtime').innerHTML=gt}
    const inf=`${idx+1}/${clips.length} · ${esc(c.clip)} · <span title="相机时钟 ${esc(c.clock)}（可能不准）">${esc(c.when)}</span> · 本段 ${fmt(t)} / ${fmt(c.dur)}`;
    if($('info').dataset.t!==inf){$('info').dataset.t=inf;$('info').innerHTML=inf}
    // controls: play icon, speaker + slider, auto-hide (see fpPoke)
    playUI(!cur.paused||nxtGo);
    const mo=cur.muted||!cur.volume;setIcon($('mute'),mo?'mute':'vol',mo?'取消静音（M）':'静音（M）');
    $('volS').firstElementChild.style.width=`calc((100% - 16px)*${mo?0:cur.volume})`;
    const idle=!PIN&&!cur.paused&&!act&&scrub==null&&!ui.matches(':hover');
    if(stage.classList.contains('idle')!==idle)stage.classList.toggle('idle',idle);
    const fi=idle&&fsOn();if(document.body.classList.contains('fpidle')!==fi)document.body.classList.toggle('fpidle',fi);
    {const rs=used[c.clip]||[], on=rs.some(([a,b])=>t>=a-0.05&&t<=b+0.05), L=$('inlamp');
     if(L){L.classList.toggle('off-edl',!hasEdl); if(L.classList.contains('on')!==on){L.classList.toggle('on',on);
       L.querySelector('span').textContent=on?'在成片里':'未用'}}}
    const p=srtCache[c.clip];
    if(p&&p.v!==undefined){
      const line=p.v.find(s=>t>=s.t0&&t<s.t1);
      const key=c.clip+'|'+(line?line.text:'');
      if(key!==lastCapKey){lastCapKey=key;
        $('cap').innerHTML=line?'<span>'+esc(line.text)+'</span>':''}
    }else if(p&&!p.w){p.w=1;p.then(v=>p.v=v)}
    handoff();
  }
  requestAnimationFrame(tick)}
setInterval(updEst,2000);

(async()=>{
  clips=await (await fetch('/api/clips')).json();
  if(!clips.length){$('msg').textContent='没找到素材（01 - Unedited 里没有 MP4）';return}
  build();setSpeed(speed);stage.classList.add('has');
  let su=true;try{su=localStorage.getItem('fp_showuse2')!=='0'}catch(e){}
  $('showuse').checked=su;document.body.classList.toggle('showuse',su);
  $('showuse').onchange=e=>{document.body.classList.toggle('showuse',e.target.checked);
    try{localStorage.setItem('fp_showuse2',e.target.checked?'1':'0')}catch(_){}};await loadUsage();
  $('msg').textContent='';show(0,0,false);requestAnimationFrame(tick);
  setInterval(loadUsage,10000);
  initQA();
  let t0='list';try{if(localStorage.getItem('fp_tab')==='qpanel')t0='qpanel'}catch(e){}
  if(t0!=='list')setTab(t0);
})();
// ---- questions for the creator, popping up beside the video at their raw-clip time
function initQA(){
  const pos=q=>{if(!q.clip||typeof q.clip_t!=='number')return null;
    const i=clips.findIndex(c=>c.clip===q.clip);return i<0?null:starts[i]+Math.min(q.clip_t,clips[i].dur||q.clip_t)};
  const api=initQuestions({
    root:$('qpanel'), card:$('qcard'), pos,
    count:(open,n)=>{const e=$('qcount');e.textContent=open||n;e.classList.toggle('open',open>0);
      if(!n&&!$('qpanel').hidden)setTab('list')},
    now:()=>clips.length&&cur.readyState>=1?starts[idx]+(cur.currentTime||0):null,
    playing:()=>!cur.paused&&!cur.ended,
    pause:()=>cur.pause(),
    seek:g=>{let i=0;while(i+1<clips.length&&starts[i+1]<=g)i++;show(i,g-starts[i],true)},
    label:q=>`${q.clip} · ${fmt(q.clip_t)}`,
    markers:it=>{$('qms').innerHTML=total?it.map(({q,p})=>`<div class="qm${q.answer?' done':''}" data-id="${esc(q.id)}" style="left:${p/total*100}%" title="${esc(q.clip+' · '+fmt(q.clip_t)+' '+q.text)}"></div>`).join(''):''},
  });
  $('qms').addEventListener('click',e=>{const m=e.target.closest('.qm');if(m)api.jump(m.dataset.id)});
}
// tab title follows playback: "▶ 12/79 · 81 - USVI · 原片预览"
setInterval(()=>{if(!clips.length)return;
  document.title=(cur.paused?'':'▶ ')+(idx+1)+'/'+clips.length+' · '+PNAME+' · 原片预览'},1000);
</script>
<script>
__QA_JS__
</script><script>(function(){const L=document.getElementById('lists'),b=document.getElementById('listTog');
let open=false;try{open=localStorage.getItem('fp_lists_open')==='1'}catch(e){}
const set=o=>{open=o;L.classList.toggle('closed',!o);b.textContent=o?'收起 ▴':'展开 ▾';try{localStorage.setItem('fp_lists_open',o?'1':'0')}catch(e){}};
set(open);b.addEventListener('click',e=>{e.stopPropagation();set(!open)});
document.querySelectorAll('.tabs .tab[data-tab]').forEach(t=>t.addEventListener('click',()=>{if(!open)set(true)}));})();</script></body></html>
"""
PAGE = CHAT.inject(QS.inject(PAGE.replace("__THEME_CSS__", THEME.CSS)).replace("</body>", "<script>window.chatCtx=()=>({clip:(clips[idx]||{}).clip,clip_t:Math.round((cur.currentTime||0)*10)/10});"
    # click a note's time in the chat: open that raw clip at that second (a cut-page note: the raw moment under it)
    "window.chatSeek=async m=>{const c=m.ctx||{};let clip=c.clip,t=c.clip_t;"
    "if(!clip){try{const r=await (await fetch('/api/chat/locate?id='+m.id)).json();clip=r.clip;t=r.clip_t}catch(e){}}"
    "const i=clips.findIndex(x=>x.clip===clip);if(i<0)return null;show(i,Math.max(0,(+t||0)-2),true);"
    "return {label:'原片 '+clip.slice(-6,-2)+' @ '+(+t||0).toFixed(1)+'s'}};"
    # 审片 app: 框选 on the picture, J/K/L etc., R = the same moment in the cut (appbridge.py)
    "window.chatVideo=()=>clips.length?cur:null;"
    "window.appHooks={kind:'raw',video:()=>clips.length?cur:null,rate:()=>speed,setRate:r=>setSpeed(r),"
    "here:()=>({clip:(clips[idx]||{}).clip,clip_t:Math.round((cur.currentTime||0)*100)/100}),btnHost:()=>document.querySelector('.below'),"
    "seek:d=>{const i=clips.findIndex(x=>x.clip===d.clip);if(i<0){window.abToast&&abToast('找不到这段原片');return}"
    "const su=$('showuse');if(!su.checked){su.checked=true;su.onchange&&su.onchange({target:su})}show(i,Math.max(0,+d.t||0),false)}};"
    "</script></body>", 1), "raw")
PAGE = AB.inject(PAGE)


def main():
    global PROJECT
    ap = argparse.ArgumentParser(description="Watch all raw clips of a trip back-to-back")
    ap.add_argument("project", help="project folder name under ~/Desktop, or a path")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--read-only", action="store_true", help="never write into the project (审片 app, other folders)")
    a = ap.parse_args()
    PROJECT = os.path.abspath(E.project_dir(a.project))
    if not os.path.isdir(PROJECT):
        raise SystemExit(f"No project folder: {PROJECT}")
    if a.read_only:
        AB.read_only(app)
    n = len(clip_list())
    print(f"{n} clips in {source_dir()}")
    print(f"Footage player: http://{a.host}:{a.port}/")
    app.run(host=a.host, port=a.port, threaded=True, debug=False)


if __name__ == "__main__":
    main()
