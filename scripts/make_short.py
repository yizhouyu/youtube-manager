#!/usr/bin/env python3
"""Render a vertical YouTube Short (1080x1920, 30 fps) from 16:9 source clips, driven by a JSON spec.

    ./venv/bin/python scripts/make_short.py <project>/02 - Export/edit/shorts/<slug>.json [--out out.mp4] [--check]

Output: <project>/02 - Export/shorts/<slug>.mp4 by default (next to thumbnail/), the permanent
archive of every Short's final file -- keep it after upload and list it in that folder's README.md
(file -> YouTube id, publish time, spec). --out or the spec's "output" override it (tests only).

Spec (all times in seconds; segment times and keyframes are SOURCE-clip seconds):

{
  "project": "NN - Trip Name",          # optional: resolves clips to <project>/01 - Unedited/<clip>.MP4
  "output": "/abs/path/short.mp4",      # optional; default <project>/02 - Export/shorts/<spec stem>.mp4
  "style": "punch",                     # punch: heavy captions, {keyword} highlight, pop-in (see below)
                                        # classic (default): the editor's subtitle look, static
  "grades": {"default": "eq=contrast=1.07:saturation=1.2"},   # named ffmpeg color chains (optional)
  "segments": [
    {"clip": "GX015168",                # file stem in the source dir, or an absolute path
     "in": 8.0, "out": 18.0,
     "grade": "default",                # key into grades (optional)
     "audio": "ambient",                # voice (1.0) | ambient (0.35) | mute; "gain_db" adds on top
     "denoise": "wind",                 # optional: true | "wind" = the film's shot clean-up filters (also
                                        # inside audio_from); use it where the film's shot has it
     "mode": "crop",                    # crop: 9:16 window that follows the subject
                                        # letterbox: whole 16:9 frame over a blurred fill
     "x": [[8.0, 0.26], [12.0, 0.30]],  # crop centre as 0-1 of the source width; a number = static.
                                        # Keyframes are smoothed (no jerky pans); clamped to the frame.
     "y": 0.5, "zoom": 1.0,             # crop: vertical centre (number or keyframes like x; only moves
                                        # when zoom > 1) and extra punch-in (1 = full height)
     "speed": 1.0,                      # >1 = timelapse (audio muted)
     "ramp": [[8.0, 1.0], [10.0, 2.2]], # speed ramp: speed keyframes (source time), linear in between;
                                        # replaces "speed"; the clip's own audio is muted
     "cuts": [[11.2, 12.0]],            # jump cuts: source ranges removed (dead air, a repeated word)
     "jump_zoom": 1.08,                 # with cuts: every other piece is punched in by this factor
     "audio_from": {"clip": "GX015170", "in": 3.2, "audio": "voice", "gain_db": 0,
                    "subs": [{"t0": 3.3, "t1": 5.0, "text": "..."}]},  # voice over B-roll (J/L cut):
                                        # sound from another clip; its subs are in THAT clip's seconds
     "subs": [{"t0": 8.2, "t1": 11.0, "text": "...", "kind": "speech"}]}  # speech | note; "\\n" = line
  ],                                    # break; {word} = keyword highlight (punch style)
  "captions": [{"t0": 0, "t1": null, "text": "...", "style": "headline"}],  # OUTPUT seconds;
                                        # t1 null = to the end; style headline | speech | note
  "hook": {"text": "...\\n一只{...}", "sub": "place · region", "t1": 1.8, "y": 0.16},
                                        # big title that pops in over the first ~1.5-2 s and fades out
                                        # (y = top of the block, 0-1 of H; "size" overrides 118 px)
  "cta": true,                          # end CTA that sends viewers to the long video (defaults below):
                                        # 「完整版👇 点{左下角}的链接」 + a yellow arrow bobbing down-left at
                                        # the Related-video chip (RELATED_CHIP, bottom-left above the
                                        # channel name), a bell (assets/sfx/cta_bell.wav) when it appears,
                                        # and the spoken line 「完整版在左下角，点进去看」 (edge-tts Yunxi,
                                        # broadcast-VO chain, bed ducked) right after -- both placed after
                                        # any speech still running; the build stops if it can't fit.
                                        # Override: {"text", "button" (adds a red pill), "dur" (3.0),
                                        # "voice": false | {"text", "voice", "rate", "gain_db", "duck_db"},
                                        # "voice_delay" (0.35), "bell": false | {"file", "bell_lu" (-5)}}.
                                        # Captions still on screen then are lifted above it.
  "loop_xfade": 0.35,                   # last N s dissolve into the first frame, so the loop is seamless
  "music": {"file": "music/track.mp3", "in": 0, "volume": 0.30, "duck": 0.08,
            "match": true,              # loudness-match the track to -14 LUFS first (volume is then
                                        # relative to that; ~0.45 / duck 0.12 is a lively bed)
            "start": 0.0, "fade_in": 0.05, "gain_db": 0},  # output second the music enters
                                        # (natural sound first); file is relative to
                                        # <project>/02 - Export/edit/ or absolute; ducked under speech subs
  "note_style": "glass",                # notes as the long video's dark glass pane (ep 124 on;
                                        # "paper" = the cream chip of ep 110-123)
  "voiceover": [{"t": 0.2, "text": "...", "voice": "zh-CN-YunxiNeural", "rate": "-5%",
                 "gain_db": 0, "caption": true}],   # edge-tts lines at OUTPUT seconds, levelled like the
                                        # CTA line (the bed ducks under them); caption: true = a speech
                                        # caption for its span; they count as speech for music + CTA
  "sfx": [{"t": 0.6, "file": "/abs/hit.wav", "gain_db": -6}],   # extra sounds at OUTPUT seconds
  "overlays": [{"t0": 0, "t1": 2.0, "png": "/abs/full_frame.png", "anim": "shake",
                "fade_out": 0}],        # extra full-frame RGBA layers (a HUD, a flash...): anim pop | rise
                                        # | bob | shake (8-frame jolt) | blink (4 Hz) | flash (fades out)
  "caption_bottom": 0.675,              # where speech/note blocks end (fraction of H); per-sub "y" overrides
  "loudness": {"I": -14, "TP": -1.5},
  "edge_fade": 0.15                     # audio fade at start/end; no video fade, so the Short loops
}

Captions are drawn inside the Shorts safe zone: clear of the top bar, of the right-hand action
buttons and of the bottom title/channel overlay. Speech captions must be what was actually said;
"note" captions are the editor's labels for silent shots (classic: soft yellow; punch: white on a
dark plate, so they never read as dialogue). In punch style {braces} mark keywords, drawn yellow;
the braces are not shown (classic style strips them).

All text is composited into one RGBA overlay track (a PNG sequence whose repeated frames are hard
links), so pop-in, fade and bob animations cost almost nothing.

--check writes full-size frames plus a phone-size contact sheet (with the unsafe zones shaded) and a
1 fps sheet (pace check) to <spec stem>_check/ next to the spec (so the shorts/ archive holds only
final files), to look at before uploading. The report lists every shot's length.
"""
import argparse
import copy
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, REPO)

import numpy as np  # noqa: E402
from PIL import Image, ImageDraw, ImageFilter, ImageFont  # noqa: E402

from src.editor import edl as E  # noqa: E402
from src.editor import overlays as O  # noqa: E402

W, H, FPS, SR = 1080, 1920, 30, 48000
AUDIO_GAIN = {"voice": 1.0, "ambient": 0.35, "mute": 0.0}
# Shorts safe zone on a 1080x1920 frame (YouTube overlays: top bar, right-hand buttons, bottom
# title / channel / description). Keep text inside it.
SAFE = {"top": 220, "bottom": 480, "right": 150, "left": 60}
CAPTION_BOTTOM = 0.675  # speech / note block ends here (fraction of H), well above the bottom overlay
HEADLINE_TOP = 0.125
HILITE = (255, 212, 0, 255)       # keyword yellow (the covers use the same)
# CTA (creator, 2026-10-04): send viewers to the long video through the Short's Related-video link,
# which YouTube draws as a tappable chip at the bottom-left, just above the channel name and title.
# No 「关注」 pill: viewers didn't know the Short links to the full video.
CTA_TEXT = "完整版👇 点{左下角}的链接"
CTA_BUTTON = None                 # a spec may still add a red pill ("button": "关注")
CTA_RED = (255, 0, 51, 255)
CTA_DUR = 3.0                     # s; bell + overlay at the start, the spoken line right after
RELATED_CHIP = (0.12, 0.80, 0.35, 0.86)   # x0, y0, x1, y1 (fraction of W/H) of the Related-video chip
CTA_VOICE = {"text": "完整版在左下角，点进去看", "voice": "zh-CN-YunxiNeural", "rate": "-5%"}
CTA_BELL = os.path.join(REPO, "assets", "sfx", "cta_bell.wav")
EDGE_TTS = os.path.join(REPO, "venv", "bin", "edge-tts")
EMOJI_FONT = "/System/Library/Fonts/Apple Color Emoji.ttc"


def run(cmd, **kw):
    """Run ffmpeg/ffprobe at low priority (the machine is usually busy with other renders)."""
    r = subprocess.run(["nice", "-n", "10", *cmd], capture_output=True, text=True, **kw)
    if r.returncode:
        raise RuntimeError(f"{cmd[0]} failed:\n{r.stderr[-3000:]}")
    return r


def probe(path):
    r = run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
             "stream=width,height:format=duration", "-of", "json", path])
    j = json.loads(r.stdout)
    s = j["streams"][0]
    return s["width"], s["height"], float(j["format"]["duration"])


def has_audio(path):
    r = run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index",
             "-of", "csv=p=0", path])
    return bool(r.stdout.strip())


def denoise_filters(mode, audio="voice"):
    """A segment's `"denoise"` (true | "wind") -> the long video's clean-up filters for the same sound
    (src.editor.render._shot_filters), so a wind-masked line sounds the same in the Short as in the film."""
    if not mode:
        return []
    from src.editor.render import _shot_filters
    return _shot_filters({}, {"denoise": mode, "audio": audio})[2:]


# ---------------------------------------------------------------- crop path

def smooth_track(keys, t_in, t_out, speed=1.0, step=0.2, sigma=0.35):
    """Keyframes [(src_t, x)] -> [(local_t, x)] sampled every `step` s, linearly interpolated and then
    Gaussian-smoothed so the virtual camera eases instead of snapping between keyframes."""
    if isinstance(keys, (int, float)):
        return [(0.0, float(keys))]
    keys = sorted((float(t), float(x)) for t, x in keys)

    def lin(t):
        if t <= keys[0][0]:
            return keys[0][1]
        for (a, xa), (b, xb) in zip(keys, keys[1:]):
            if t <= b:
                return xa + (xb - xa) * (t - a) / max(1e-6, b - a)
        return keys[-1][1]

    step = max(step, (t_out - t_in) / 50)  # ffmpeg rejects very long crop expressions (~100+ terms)
    n = max(2, int(math.ceil((t_out - t_in) / step)) + 1)
    ts = [t_in + (t_out - t_in) * i / (n - 1) for i in range(n)]
    raw = [lin(t) for t in ts]
    if len(keys) == 1:
        return [(0.0, raw[0])]
    rad = max(1, int(round(3 * sigma / step)))
    wts = [math.exp(-0.5 * (k * step / sigma) ** 2) for k in range(-rad, rad + 1)]
    out = []
    for i in range(n):
        acc = sw = 0.0
        for k, wk in zip(range(-rad, rad + 1), wts):
            j = min(n - 1, max(0, i + k))
            acc += raw[j] * wk
            sw += wk
        out.append(((ts[i] - t_in) / speed, acc / sw))
    return out


def piecewise_expr(points, lo, hi, prec=1, var="t"):
    """Flat (non-nested) ffmpeg expression for a piecewise-linear function of `var`, clamped to [lo, hi]."""
    pts = [(t, min(hi, max(lo, v))) for t, v in points]
    if len(pts) == 1:
        return f"{pts[0][1]:.{prec}f}"
    terms = []
    for (a, va), (b, vb) in zip(pts, pts[1:]):
        slope = (vb - va) / max(1e-6, b - a)
        terms.append(f"gte({var},{a:.4f})*lt({var},{b:.4f})*({va:.{prec}f}+({var}-{a:.4f})*{slope:.5f})")
    terms.append(f"gte({var},{pts[-1][0]:.4f})*{pts[-1][1]:.{prec}f}")
    terms.insert(0, f"lt({var},{pts[0][0]:.4f})*{pts[0][1]:.{prec}f}")
    return "+".join(terms)


# ---------------------------------------------------------------- time map (speed / ramp)

class TimeMap:
    """Source seconds -> output seconds from the segment start, for a constant speed or a ramp."""

    def __init__(self, seg):
        self.t_in, self.t_out = float(seg["in"]), float(seg["out"])
        dur = self.t_out - self.t_in
        ramp = seg.get("ramp")
        if ramp:
            keys = sorted((float(t), max(0.25, float(s))) for t, s in ramp)

            def spd(t):
                if t <= keys[0][0]:
                    return keys[0][1]
                for (a, sa), (b, sb) in zip(keys, keys[1:]):
                    if t <= b:
                        return sa + (sb - sa) * (t - a) / max(1e-6, b - a)
                return keys[-1][1]
            n = max(2, min(40, int(math.ceil(dur / 0.1))))
            src = [self.t_in + dur * i / n for i in range(n + 1)]
            out = [0.0]
            for a, b in zip(src, src[1:]):  # trapezoid on 1/speed
                out.append(out[-1] + (b - a) * 0.5 * (1 / spd(a) + 1 / spd(b)))
            self.pts = [(s - self.t_in, o) for s, o in zip(src, out)]
            self.ramped = True
        else:
            k = max(0.25, float(seg.get("speed", 1.0) or 1.0))
            self.pts = [(0.0, 0.0), (dur, dur / k)]
            self.ramped = k != 1.0
        self.out_dur = self.pts[-1][1]

    def __call__(self, t_src):
        x = min(max(t_src - self.t_in, 0.0), self.pts[-1][0])
        for (a, oa), (b, ob) in zip(self.pts, self.pts[1:]):
            if x <= b:
                return oa + (ob - oa) * (x - a) / max(1e-9, b - a)
        return self.pts[-1][1]

    def setpts(self):
        """setpts filter (applied after PTS-STARTPTS) that retimes the segment."""
        if len(self.pts) == 2:
            k = self.pts[1][0] / max(1e-9, self.pts[1][1])
            return f"setpts=PTS/{k:.6f}"
        return f"setpts='({piecewise_expr(self.pts, 0, 1e6, prec=5, var='T')})/TB'"


# ---------------------------------------------------------------- text

def _parse_marked(text):
    """'a{bc}d' -> [('a', False), ('b', True), ('c', True), ('d', False)] (braces removed)."""
    out, hl = [], False
    for ch in text:
        if ch == "{":
            hl = True
        elif ch == "}":
            hl = False
        else:
            out.append((ch, hl))
    return out


_NO_LINE_START = set("，。、！？；：,.!?;:)）」』”’…·")


def _wrap_marked(d, chars, font, max_w, balance=True):
    """Greedy wrap of [(ch, hl)] (CJK per character, Latin words kept whole), no punctuation at a
    line start, then re-wrapped to even line lengths so a short orphan never dangles."""
    def greedy(limit):
        lines, cur = [], []
        for c in chars:
            s = "".join(x[0] for x in cur)
            if cur and d.textlength(s + c[0], font=font) > limit:
                if c[0] in _NO_LINE_START:        # keep punctuation on the line it closes
                    cur.append(c)
                    lines.append(cur)
                    cur = []
                    continue
                cut = s.rfind(" ") if c[0].isascii() and c[0] != " " else -1
                if c[1] and cur[-1][1]:            # never split a {keyword}: break before it
                    k = len(cur)
                    while k > 0 and cur[k - 1][1]:
                        k -= 1
                    if k > 0:
                        lines.append(cur[:k])
                        cur = cur[k:] + [c]
                        continue
                if cut > 0:
                    lines.append(cur[:cut])
                    cur = cur[cut + 1:] + [c]
                else:
                    lines.append(cur)
                    cur = [c]
            else:
                cur.append(c)
        if cur:
            lines.append(cur)
        return lines
    lines = greedy(max_w)
    if balance and len(lines) > 1:
        total = d.textlength("".join(c[0] for c in chars), font=font)
        target = total / len(lines) * 1.04
        for extra in (0, 0.04, 0.08, 0.12, 0.2):
            alt = greedy(min(max_w, target * (1 + extra)))
            if len(alt) == len(lines):
                return alt
    return lines


def _runs(line):
    runs, cur, flag = [], "", None
    for ch, h in line:
        if flag is None or h == flag:
            cur += ch
        else:
            runs.append((cur, flag))
            cur = ch
        flag = h
    if cur:
        runs.append((cur, flag))
    return runs


def _is_emoji(ch):
    o = ord(ch)
    return o >= 0x1F000 or 0x2600 <= o <= 0x27BF or o in (0x2B05, 0x2B06, 0x2B07, 0x2199)


_EMOJI = {}


def _emoji_img(ch, size):
    """Colour emoji (Apple Color Emoji only renders at 160 px) scaled to sit like a CJK glyph of `size`."""
    if (ch, size) not in _EMOJI:
        ef = ImageFont.truetype(EMOJI_FONT, 160)
        im = Image.new("RGBA", (240, 240), (0, 0, 0, 0))
        ImageDraw.Draw(im).text((40, 40), ch, font=ef, embedded_color=True)
        im = im.crop(im.getbbox())
        k = 1.15 * size / im.height
        _EMOJI[(ch, size)] = im.resize((max(1, int(im.width * k)), max(1, int(im.height * k))), Image.LANCZOS)
    return _EMOJI[(ch, size)]


def _pieces(s):
    """Split a run into text pieces and single emoji (the text fonts have no emoji glyphs)."""
    out, cur = [], ""
    for ch in s:
        if _is_emoji(ch):
            if cur:
                out.append((cur, False))
            out.append((ch, True))
            cur = ""
        else:
            cur += ch
    if cur:
        out.append((cur, False))
    return out


def _piece_w(d, s, emo, font):
    return _emoji_img(s, font.size).width + 0.16 * font.size if emo else d.textlength(s, font=font)


def _draw_marked_line(d, x0, y, line, font, stroke, fill=(255, 255, 255, 255), hl=HILITE,
                      stroke_fill=(0, 0, 0, 240)):
    x = x0
    for s, h in _runs(line):
        for p, emo in _pieces(s):
            if emo:   # centred on the real glyph box of a CJK character on this line
                e = _emoji_img(p, font.size)
                _, gt, _, gb = d.textbbox((x, y), "国", font=font)
                d._image.alpha_composite(e, (int(x + 0.08 * font.size), int((gt + gb - e.height) / 2)))
            else:
                d.text((x, y), p, font=font, fill=hl if h else fill, stroke_width=stroke, stroke_fill=stroke_fill)
            x += _piece_w(d, p, emo, font)


def _line_w(d, line, font):
    return sum(_piece_w(d, p, emo, font) for p, emo in _pieces("".join(c[0] for c in line)))


def _ink_box(d, x0, y, line, font, stroke):
    """The real glyph box (incl. stroke) of a marked line drawn at (x0, y). CJK fonts put the glyphs
    well below the nominal line top, so plates must be centred on this, not on y .. y + size."""
    s = "".join(c[0] for c in line)
    txt = "".join(p for p, emo in _pieces(s) if not emo) or "国"
    l, t, r, b = d.textbbox((x0, y), txt, font=font, stroke_width=stroke)
    if any(emo for _, emo in _pieces(s)):
        _, gt, _, gb = d.textbbox((x0, y), "国", font=font, stroke_width=stroke)
        t, b = min(t, gt), max(b, gb)
    return x0 - stroke, t, max(r, x0 + _line_w(d, line, font) + stroke), b


def _shadow(im, radius=10, alpha=150, offset=(0, 6)):
    """Soft drop shadow under everything opaque in `im` (full-frame RGBA)."""
    a = im.getchannel("A").point(lambda v: v * alpha // 255)
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
    sh.putalpha(a)
    sh = sh.filter(ImageFilter.GaussianBlur(radius))
    out = Image.new("RGBA", im.size, (0, 0, 0, 0))
    out.paste(sh, offset, sh)
    return Image.alpha_composite(out, im)


def caption_png(text, style, cache, bottom=CAPTION_BOTTOM):
    """Classic full-frame RGBA caption in the editor's style, placed inside the Shorts safe zone.
    headline: heavy face at the top, shrunk to fit one line when it can; speech / note: a block whose
    last line ends at `bottom` (fraction of H) -- raise it when the subject sits low in the frame."""
    def render():
        im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        max_w = W - SAFE["left"] - SAFE["right"] - 20
        cx = (SAFE["left"] + W - SAFE["right"]) / 2   # centred in the safe zone, clear of the buttons
        if style == "headline":
            size, fill = 84, "white"
            f = O._font(O.TITLE_FONTS, size)
            while size > 58 and max(d.textlength(p, font=f) for p in text.split("\n")) > max_w:
                size -= 2
                f = O._font(O.TITLE_FONTS, size)
        else:
            size = 76 if style == "speech" else 72
            f = O._font(O.SUB_FONTS, size)
            fill = O.NOTE_COLOR if style == "note" else "white"
        lines = [ln for part in text.split("\n") for ln in O._wrap(d, part, f, max_w)]  # "\n" = manual break
        lh = int(size * 1.28)
        y = int(H * HEADLINE_TOP) if style == "headline" else int(H * bottom) - lh * len(lines)
        y = max(SAFE["top"], y)
        for ln in lines:
            d.text((cx, y), ln, font=f, fill=fill, anchor="ma",
                   stroke_width=max(4, size // 6), stroke_fill=(0, 0, 0, 235))
            y += lh
        assert y <= H - SAFE["bottom"], f"caption runs into the bottom overlay: {text}"
        return im
    return O._cached(cache, f"short|{style}|{text}|{bottom}|{W}x{H}", render)


PAPER_NOTE = {"bg": (246, 238, 218, 236), "fg": (28, 40, 70, 255), "bar": (191, 13, 62, 255)}


def paper_note_png(text, cache, bottom=CAPTION_BOTTOM):
    """Note as the long video's cream paper chip (navy text, red bar on the left, soft shadow; EDL
    note_style "paper", ep 110), centred in the Shorts safe zone, its bottom edge at `bottom`."""
    def render():
        im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        size = 62
        f = O._font(O.SUB_FONTS, size, text)
        max_w = W - SAFE["left"] - SAFE["right"] - 120
        lines = [ln for part in text.split("\n") for ln in O._wrap(d, part, f, max_w)]
        lh = int(size * 1.32)
        padx, pady, bar = int(size * 0.62), int(size * 0.38), max(5, int(size * 0.11))
        tw = max(d.textlength(ln, font=f) for ln in lines)
        bw = int(tw + 2 * padx + bar + size * 0.32)
        bh = int(lh * len(lines) - (lh - size) + 2 * pady)
        cx = (SAFE["left"] + W - SAFE["right"]) / 2
        x0, y0 = int(cx - bw / 2), max(SAFE["top"], int(H * bottom) - bh)
        r = int(size * 0.28)
        sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(sh).rounded_rectangle([x0, y0 + 8, x0 + bw, y0 + bh + 8], radius=r, fill=(0, 0, 0, 80))
        im = Image.alpha_composite(im, sh.filter(ImageFilter.GaussianBlur(20)))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle([x0, y0, x0 + bw, y0 + bh], radius=r, fill=PAPER_NOTE["bg"])
        bx = x0 + int(size * 0.32)
        d.rounded_rectangle([bx, y0 + int(pady * 0.9), bx + bar, y0 + bh - int(pady * 0.9)], radius=bar // 2,
                            fill=PAPER_NOTE["bar"])
        y = y0 + pady
        for ln in lines:
            d.text((bx + bar + padx, y - int(size * 0.06)), ln, font=f, fill=PAPER_NOTE["fg"])
            y += lh
        assert y0 + bh <= H - SAFE["bottom"] + 10, f"note runs into the bottom overlay: {text}"
        return im
    return O._cached(cache, f"paper|{text}|{bottom}|{W}x{H}", render)


def glass_note_png(text, cache, bottom=CAPTION_BOTTOM):
    """Note as the long video's glass pane (EDL note_style "glass", ep 124): dark tint, hairline light edge,
    PingFang SC Semibold in white, centred in the Shorts safe zone, bottom edge at `bottom`. No blur here
    (Shorts layers are plain PNGs), so the tint is a little darker than the long video's."""
    def render():
        from PIL import ImageChops
        im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        size = 60
        f = O._face(O.GLASS_FONTS, size, text)
        max_w = W - SAFE["left"] - SAFE["right"] - 110
        lines = [ln for part in text.split("\n") for ln in O._wrap(d, part, f, max_w)]
        lh = int(size * 1.36)
        padx, pady = int(size * 0.8), int(size * 0.42)
        tw = max(d.textlength(ln, font=f) for ln in lines)
        bw, bh = int(tw + 2 * padx), int(lh * len(lines) - (lh - size * 1.18) + 2 * pady)
        cx = (SAFE["left"] + W - SAFE["right"]) / 2
        x0, y0 = int(cx - bw / 2), max(SAFE["top"], int(H * bottom) - bh)
        r = int(min(bh / 2, size * 0.55))
        mask = Image.new("L", (W, H), 0)
        mask.paste(O._rounded_mask(bw, bh, r), (x0, y0))
        sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(sh).rounded_rectangle([x0, y0 + 8, x0 + bw, y0 + bh + 10], radius=r, fill=(0, 0, 0, 80))
        sh = sh.filter(ImageFilter.GaussianBlur(18))
        sh.putalpha(ImageChops.multiply(sh.getchannel("A"), ImageChops.invert(mask)))
        im = Image.alpha_composite(im, sh)
        pane = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        pane.paste(Image.new("RGBA", (W, H), (14, 16, 22, 190)), (0, 0), mask)
        im = Image.alpha_composite(im, pane)
        d = ImageDraw.Draw(im)
        d.rounded_rectangle([x0, y0, x0 + bw - 1, y0 + bh - 1], radius=r, outline=O.GLASS_NOTE["edge"], width=2)
        y = y0 + pady
        for ln in lines:
            d.text((cx, y - int(size * 0.08)), ln, font=f, fill=O.GLASS_NOTE["fg"], anchor="ma")
            y += lh
        assert y0 + bh <= H - SAFE["bottom"] + 10, f"note runs into the bottom overlay: {text}"
        return im
    return O._cached(cache, f"glass{O.GLASS_VERSION}|{text}|{bottom}|{W}x{H}", render)


def punch_caption_png(text, style, cache, bottom=CAPTION_BOTTOM):
    """Punch style: heavy face, thick stroke + soft shadow, {keyword} in yellow. speech = bare text;
    note = the same on a dark rounded plate (so a label never reads as dialogue)."""
    def render():
        im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        max_w = W - SAFE["left"] - SAFE["right"] - 40
        cx = (SAFE["left"] + W - SAFE["right"]) / 2
        size = 84 if style == "speech" else 68

        def lay(sz):
            ft = O._font(O.TITLE_FONTS, sz)
            return ft, [ln for part in text.split("\n") for ln in _wrap_marked(d, _parse_marked(part), ft, max_w)]
        f, lines = lay(size)
        while size > 56 and len(lines) > 3:
            size -= 4
            f, lines = lay(size)
        stroke = max(6, size // 9)
        lh = int(size * 1.24)
        y = max(SAFE["top"], int(H * bottom) - lh * len(lines))
        if style == "note":
            # the plate hugs the real glyph box with equal padding top and bottom (creator, 2026-10-04:
            # the text sat on the plate's bottom edge -- CJK glyphs start well below the line top)
            stroke = max(3, size // 16)
            boxes = [_ink_box(d, cx - _line_w(d, ln, f) / 2, y + k * lh, ln, f, stroke) for k, ln in enumerate(lines)]
            pad, padx = round(0.4 * size), round(0.5 * size)
            pw = max(b[2] - b[0] for b in boxes) + 2 * padx
            top, bot = min(b[1] for b in boxes) - pad, max(b[3] for b in boxes) + pad
            plate = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            ImageDraw.Draw(plate).rounded_rectangle(
                [cx - pw / 2, top, cx + pw / 2, bot], radius=min(26, (bot - top) / 2), fill=(12, 14, 20, 155))
            im = Image.alpha_composite(im, plate)
            d = ImageDraw.Draw(im)
        for ln in lines:
            _draw_marked_line(d, cx - _line_w(d, ln, f) / 2, y, ln, f, stroke)
            y += lh
        assert y <= H - SAFE["bottom"] + 10, f"caption runs into the bottom overlay: {text}"
        return _shadow(im, 8, 130, (0, 5))
    return O._cached(cache, f"punch|{style}|{text}|{bottom}|{W}x{H}", render)


def hook_png(hook, cache):
    """First-seconds hook: big heavy title (keywords yellow) with an optional sub line on a
    translucent pill, plus a soft top scrim as a separate layer (it must not scale with the
    title's pop). y = top of the title block (fraction of H). Returns (title png, scrim png)."""
    text, sub = hook["text"], hook.get("sub", "")
    top = float(hook.get("y", 0.16))

    def render(part):
        im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        max_w = W - SAFE["left"] - SAFE["right"] - 10
        cx = (SAFE["left"] + W - SAFE["right"]) / 2
        parts = [_parse_marked(p) for p in text.split("\n")]
        size = int(hook.get("size", 118))
        f = O._font(O.TITLE_FONTS, size)
        while size > 84 and any(_line_w(d, p, f) > max_w for p in parts):   # each manual line on one line
            size -= 4
            f = O._font(O.TITLE_FONTS, size)
        lines = [ln for p in parts for ln in _wrap_marked(d, p, f, max_w)]
        lh = int(size * 1.2)
        y0 = max(SAFE["top"], int(H * top))
        block_h = lh * len(lines) + (100 if sub else 0)
        scrim = Image.new("RGBA", (W, H), (0, 0, 0, 0))   # gentle top-down darkening behind the title
        sd = ImageDraw.Draw(scrim)
        y_end = y0 + block_h + 160
        if top <= 0.3:   # title near the top: darken from the top edge down
            for yy in range(0, y_end, 4):
                a = int(115 * min(1.0, (y_end - yy) / (y_end * 0.55)))
                sd.rectangle([0, yy, W, yy + 4], fill=(0, 0, 0, a))
        else:            # title lower in the frame: a band behind the block only, so the sky/subject above stays bright
            y_start = max(0, y0 - 160)
            mid, half = (y_start + y_end) / 2, (y_end - y_start) / 2
            for yy in range(y_start, y_end, 4):
                a = int(115 * min(1.0, (half - abs(yy - mid)) / (half * 0.45)))
                sd.rectangle([0, yy, W, yy + 4], fill=(0, 0, 0, max(0, a)))
        if part == "scrim":
            return scrim
        y = y0
        for ln in lines:
            _draw_marked_line(d, cx - _line_w(d, ln, f) / 2, y, ln, f, max(8, size // 10))
            y += lh
        if sub:
            fsz = 44
            fs = O._font(O.TITLE_FONTS, fsz)
            while fsz > 30 and d.textlength(sub, font=fs) + 64 > max_w:   # a long sub shrinks instead of spilling off-frame
                fsz -= 2
                fs = O._font(O.TITLE_FONTS, fsz)
            sw = d.textlength(sub, font=fs) + 64
            y += 22
            d.rounded_rectangle([cx - sw / 2, y, cx + sw / 2, y + 74], radius=37, fill=(0, 0, 0, 150))
            l_, t_, r_, b_ = d.textbbox((0, 0), sub, font=fs)   # centre the real glyph box in the pill
            d.text((cx - (l_ + r_) / 2, y + 37 - (t_ + b_) / 2), sub, font=fs, fill=(255, 255, 255, 255))
        return _shadow(im, 10, 140, (0, 6))
    key = f"{json.dumps(hook, ensure_ascii=False, sort_keys=True)}|{W}x{H}"
    return (O._cached(cache, f"hook|{key}", lambda: render("title")),
            O._cached(cache, f"hook_scrim|{key}", lambda: render("scrim")))


def cta_layout(cta):
    """Geometry shared by the CTA pieces and the caption lift -> dict: top (y where the CTA block
    starts; captions on screen then are lifted above it), text_y (top of the text line), pill (box or
    None), arrow ((x, y) start, (x, y) tip). The text sits above the bottom ~18 % UI zone; only the
    arrow tip reaches into it, at the upper-right of the Related-video chip (RELATED_CHIP)."""
    button = cta.get("button", CTA_BUTTON)
    cx0, cy0, cx1, _ = RELATED_CHIP
    tip = (W * (cx0 + 0.55 * (cx1 - cx0)), H * cy0 - 6)   # just above the chip, pointing down-left
    if button:   # optional subscribe-style pill under the line; the arrow then starts at its left side
        text_y = H * cy0 - 380
        pill = (W / 2 - 170, text_y + 104, W / 2 + 170, text_y + 214)
        start = (pill[0] - 24, (pill[1] + pill[3]) / 2 + 12)
    else:
        text_y = H * cy0 - 270
        pill = None
        start = (tip[0] + 150, text_y + 120)
    return {"top": text_y - 30, "text_y": text_y, "pill": pill, "arrow": (start, tip)}


def cta_pngs(cta, cache):
    """CTA end overlay: soft bottom scrim, one line of text (default 「完整版👇 点左下角的链接」, emoji
    allowed), an optional pill, and a separate arrow layer (animated) pointing down-left at the
    Related-video chip, the link to the long video."""
    text, button = cta.get("text", CTA_TEXT), cta.get("button", CTA_BUTTON)
    lay = cta_layout(cta)
    top = lay["top"]

    def render_main():
        im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        sc = ImageDraw.Draw(im)
        y_s = int(top - 120)
        for yy in range(y_s, H, 4):   # bottom scrim so the white line reads on sand / sky
            a = int(150 * min(1.0, (yy - y_s) / 260))
            sc.rectangle([0, yy, W, yy + 4], fill=(0, 0, 0, a))
        d = ImageDraw.Draw(im)
        size = 70
        max_w = W - SAFE["left"] - SAFE["right"] - 20   # clear of the right-hand action buttons
        cx = (SAFE["left"] + W - SAFE["right"]) / 2
        f = O._font(O.TITLE_FONTS, size)
        chars = _parse_marked(text)
        while _line_w(d, chars, f) > max_w and size > 40:
            size -= 2
            f = O._font(O.TITLE_FONTS, size)
        _draw_marked_line(d, cx - _line_w(d, chars, f) / 2, lay["text_y"], chars, f, 7)
        if lay["pill"]:
            x0, y0, x1, y1 = lay["pill"]
            d.rounded_rectangle([x0, y0, x1, y1], radius=(y1 - y0) / 2, fill=CTA_RED)
            fb = O._font(O.TITLE_FONTS, 58)
            lb = f"＋ {button}"
            l_, t_, r_, b_ = d.textbbox((0, 0), lb, font=fb)
            d.text(((x0 + x1 - l_ - r_) / 2, (y0 + y1 - t_ - b_) / 2), lb, font=fb, fill=(255, 255, 255, 255))
        return _shadow(im, 8, 120, (0, 5))

    def render_arrow():
        im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        (sx, sy), (ex, ey) = lay["arrow"]
        ang = math.atan2(ey - sy, ex - sx)
        px, py = -math.sin(ang), math.cos(ang)
        for col, grow in (((0, 0, 0, 200), 5), (HILITE, 0)):   # dark outline, then the yellow arrow
            hl, hw = 52 + grow, 34 + grow
            tx, ty = ex + grow * math.cos(ang), ey + grow * math.sin(ang)
            bx, by = ex - hl * math.cos(ang), ey - hl * math.sin(ang)
            d.line([(sx - grow * math.cos(ang), sy - grow * math.sin(ang)), (bx, by)], fill=col, width=16 + 2 * grow)
            d.ellipse([sx - 8 - grow, sy - 8 - grow, sx + 8 + grow, sy + 8 + grow], fill=col)
            d.polygon([(tx, ty), (bx + hw * px, by + hw * py), (bx - hw * px, by - hw * py)], fill=col)
        return _shadow(im, 6, 160, (0, 4))

    key = json.dumps(cta, ensure_ascii=False, sort_keys=True)
    return (O._cached(cache, f"cta|{key}|{W}x{H}", render_main),
            O._cached(cache, f"cta_arrow|{key}|{W}x{H}", render_arrow))


# ---------------------------------------------------------------- CTA audio (bell + spoken line)

def synth_bell(dur=0.8, f0=1318.5, peak_dbfs=-6.0):
    """A small struck bell (E6), synthesized so there is nothing to license: a strong fundamental
    with a slightly detuned twin (slow shimmer), the octave, an inharmonic 2.76x bell partial and
    two quick high partials for the strike, each decaying exponentially; 4 ms attack, cosine tail."""
    t = np.arange(int(dur * SR)) / SR
    parts = [(1.0, 1.0, 0.30), (1.0012, 0.35, 0.30), (2.0, 0.32, 0.17), (2.76, 0.22, 0.11),
             (5.40, 0.08, 0.05), (8.93, 0.03, 0.025), (0.5, 0.06, 0.25)]   # (ratio, amp, decay s)
    y = sum(a * np.exp(-t / tau) * np.sin(2 * np.pi * f0 * r * t + r) for r, a, tau in parts)
    y *= 0.5 - 0.5 * np.cos(np.pi * np.clip(t / 0.004, 0, 1))
    tail = int(0.12 * SR)
    y[-tail:] *= np.cos(np.linspace(0, np.pi / 2, tail)) ** 2
    return y * 10 ** (peak_dbfs / 20) / np.abs(y).max()


def ensure_bell(path=CTA_BELL):
    """assets/sfx/cta_bell.wav (48 kHz stereo, peak -6 dBFS); written from synth_bell() if missing."""
    if not os.path.exists(path):
        import wave
        y = synth_bell()
        pcm = (np.stack([y, y], 1) * 32767).astype("<i2")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with wave.open(path, "wb") as w:
            w.setnchannels(2)
            w.setsampwidth(2)
            w.setframerate(SR)
            w.writeframes(pcm.tobytes())
    return path


def _read_f32(path):
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"],
                       capture_output=True, check=True)
    return np.frombuffer(r.stdout, dtype="<f4").reshape(-1, 2)


def _write_f32(path, y):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ac", "2", "-ar", str(SR), "-i", "-",
                    "-c:a", "pcm_f32le", path], input=np.ascontiguousarray(y, dtype="<f4").tobytes(), check=True)


def tighten_pauses(y, max_gap=0.2, edge=0.03, floor_db=-40.0):
    """Trim leading/trailing silence and shorten pauses longer than `max_gap` (edge-tts holds a
    comma for ~0.45 s, too long for a 2.5 s CTA)."""
    hop = int(0.01 * SR)
    n = len(y) // hop
    if n < 3:
        return y
    rms = np.sqrt((y[:n * hop].reshape(n, hop, -1) ** 2).mean(axis=(1, 2)))
    on = rms > rms.max() * 10 ** (floor_db / 20)
    idx = np.flatnonzero(on)
    if not len(idx):
        return y
    keep, k, e = [], idx[0], int(edge * 100)
    keep.append(y[max(0, (idx[0] - e) * hop):idx[0] * hop])
    while k <= idx[-1]:
        j = k
        while j <= idx[-1] and on[j] == on[k]:
            j += 1
        seg = y[k * hop:j * hop]
        if not on[k] and (j - k) * 0.01 > max_gap:   # a long pause: keep its two ends
            h = int(max_gap * SR / 2)
            seg = np.concatenate([seg[:h], seg[-h:]])
        keep.append(seg)
        k = j
    keep.append(y[(idx[-1] + 1) * hop:min(len(y), (idx[-1] + 1 + e) * hop)])
    return np.concatenate(keep)


def cta_voice_line(spec, vcfg, work, name="cta"):
    """edge-tts line -> (wav, seconds, line LUFS): cached as MP3 in <project>/02 - Export/edit/tts/,
    put through the long-form editor's broadcast-VO chain (render.tts_processed), pauses tightened.
    Also used for the spec's "voiceover" lines (`name` keeps their work files apart)."""
    import hashlib
    from src.editor.render import tts_processed
    text, voice, rate = vcfg["text"], vcfg.get("voice", CTA_VOICE["voice"]), vcfg.get("rate", CTA_VOICE["rate"])
    key = hashlib.sha1(json.dumps([text, voice, rate], ensure_ascii=False).encode()).hexdigest()[:10]
    tdir = os.path.join(E.edit_dir(spec["project"]), "tts") if spec.get("project") else os.path.join(work, "tts")
    os.makedirs(tdir, exist_ok=True)
    mp3 = os.path.join(tdir, f"short_{'cta' if name == 'cta' else 'vo'}_{key}.mp3")
    if not os.path.exists(mp3):
        subprocess.run([EDGE_TTS, "--voice", voice, f"--rate={rate}", "--text", text,
                        "--write-media", mp3 + ".part.mp3"], capture_output=True, check=True)
        os.replace(mp3 + ".part.mp3", mp3)
    wav, line_i = tts_processed(mp3, os.path.join(work, "tts"))
    y = tighten_pauses(_read_f32(wav))
    out = os.path.join(work, f"{name}_voice.wav")
    _write_f32(out, y)
    return out, len(y) / SR, line_i


def cta_timing(total, cta, speech, voice_dur):
    """(t_cta, t_voice): the bell and the overlay at t_cta (default total - dur), the spoken line
    0.35 s later -- both after any speech still running then (never over his words). Raises when the
    line can't finish before the end: lengthen the last shot by the amount it names."""
    t_cta = max(0.0, total - float(cta.get("dur", CTA_DUR)))
    late = [b for a, b in speech if b > t_cta - 0.1 and a < total]
    if late:
        t_cta = max(t_cta, max(late) + 0.1)
    t_voice = t_cta + float(cta.get("voice_delay", 0.35)) if voice_dur else None
    end = (t_voice + voice_dur) if voice_dur else t_cta + 1.2
    if end > total - 0.05:
        raise SystemExit(f"CTA doesn't fit: speech runs until {max(late) if late else t_cta:.2f} s, the CTA "
                         f"needs until {end:.2f} s but the Short is {total:.2f} s. Lengthen the last shot by "
                         f"{end - total + 0.05:.2f} s (or shorten the line).")
    return t_cta, t_voice


def speech_ref(voice_track, speech, mix):
    """(LUFS, source) a spoken line should sit at: the median loudness of the on-camera speech spans,
    or 1 LU above the mix when nobody speaks."""
    from src.editor.render import _measure, _momentary, power_mean_lufs
    per = []
    if speech:
        t, m = _momentary(voice_track)
        for a, b in speech:
            v = power_mean_lufs([mm for tt, mm in zip(t, m) if a + 0.4 <= tt <= b + 0.1])
            if v is not None:
                per.append(v)
    if per:
        per.sort()
        return (per[len(per) // 2] + per[(len(per) - 1) // 2]) / 2, "speech"
    return _measure(mix)["I"] + 1.0, "mix+1"


def mix_layers(mix, out, voice_track, speech, vo, sfx, total):
    """Mix the spec's voiceover lines (each levelled to speech_ref + its gain_db, the bed ducked
    `duck_db` (8) under it) and sfx (file level + gain_db) into `mix` -> info list for the report."""
    ref, _ = speech_ref(voice_track, speech, mix)
    args, chain, labels, env, info = ["-i", mix], [], [], [], []
    for t, (wav, dur, line_i), cfg in vo:
        gain = max(-24.0, min(24.0, ref + 0.5 - line_i + float(cfg.get("gain_db", 0))))
        g = 10 ** (-float(cfg.get("duck_db", 8)) / 20)
        a, b, r = t - 0.05, t + dur + 0.1, 0.15
        env.append(f"{1 - g:.4f}*clip(min((t-{a:.3f}+{r})/{r},({b:.3f}+{r}-t)/{r}),0,1)")
        args += ["-i", wav]
        chain.append(f"[{len(args) // 2 - 1}:a]volume={gain:.2f}dB,afade=t=in:d=0.02,"
                     f"adelay={int(round(t * 1000))}:all=1[l{len(labels)}]")
        labels.append(f"[l{len(labels)}]")
        info.append({"vo": cfg["text"], "t": round(t, 2), "dur": round(dur, 2), "gain_db": round(gain, 1)})
    for s in sfx:
        args += ["-i", s["file"]]
        chain.append(f"[{len(args) // 2 - 1}:a]aresample={SR},aformat=sample_fmts=fltp:channel_layouts=stereo,"
                     f"volume={float(s.get('gain_db', 0)):.2f}dB,adelay={int(round(float(s['t']) * 1000))}:all=1"
                     f"[l{len(labels)}]")
        labels.append(f"[l{len(labels)}]")
        info.append({"sfx": os.path.basename(s["file"]), "t": s["t"]})
    if not labels:
        shutil.copy(mix, out)
        return info
    bed = "[0:a]"
    if env:
        chain.insert(0, f"[0:a]volume='max(0,1-({'+'.join(env)}))':eval=frame[bed]")
        bed = "[bed]"
    chain.append(f"{bed}{''.join(labels)}amix=inputs={len(labels) + 1}:normalize=0:duration=first,"
                 f"atrim=0:{total:.3f}[out]")
    script = out + ".txt"
    with open(script, "w") as f:
        f.write(";".join(chain))
    run(["ffmpeg", "-v", "error", "-y", *args, "-/filter_complex", script, "-map", "[out]",
         "-c:a", "pcm_f32le", out])
    return info


def mix_cta_audio(mix, out, voice_track, speech, t_cta, t_voice, line, bell_cfg, vcfg, total):
    """Mix the bell (at t_cta) and the spoken line (at t_voice) into `mix` (pre-master). The line sits
    at the on-camera speech level (median of the speech captions' loudness), or 1 LU above the mix
    when nobody speaks; the bed (source + music) ducks under it. The bell's loudest 400 ms sits
    `bell_lu` (default -5 LU) under that reference and never above its file level (peak -6 dBFS).
    -> info dict for the report."""
    from src.editor.render import _momentary
    ref, src = speech_ref(voice_track, speech, mix)
    info = {"t_cta": round(t_cta, 2), "ref_lufs": round(ref, 1), "ref": src}
    args, chain, labels = ["-i", mix], [], []
    bed = "[0:a]"
    if line:
        wav, dur, line_i = line
        gain = max(-24.0, min(24.0, ref + 0.5 - line_i + float(vcfg.get("gain_db", 0))))
        g = 10 ** (-float(vcfg.get("duck_db", 8)) / 20)
        a, b, r = t_voice - 0.05, t_voice + dur + 0.1, 0.15
        env = f"clip(min((t-{a:.3f}+{r})/{r},({b:.3f}+{r}-t)/{r}),0,1)"
        chain.append(f"[0:a]volume='1-{1 - g:.4f}*{env}':eval=frame[bed]")
        bed = "[bed]"
        args += ["-i", wav]
        ms = int(round(t_voice * 1000))
        chain.append(f"[{len(args) // 2 - 1}:a]volume={gain:.2f}dB,afade=t=in:d=0.02,adelay={ms}:all=1[vo]")
        labels.append("[vo]")
        info.update(voice_t=round(t_voice, 2), voice_dur=round(dur, 2), voice_gain_db=round(gain, 1))
    if bell_cfg is not False:
        bf = (bell_cfg or {}).get("file") or ensure_bell()
        _, m = _momentary(bf)
        bell_m = max(m)
        bgain = min(0.0, ref + float((bell_cfg or {}).get("bell_lu", -5.0)) - bell_m)
        args += ["-i", bf]
        ms = int(round(t_cta * 1000))
        chain.append(f"[{len(args) // 2 - 1}:a]aresample={SR},aformat=sample_fmts=fltp:channel_layouts=stereo,"
                     f"volume={bgain:.2f}dB,adelay={ms}:all=1[bell]")
        labels.append("[bell]")
        info.update(bell_t=round(t_cta, 2), bell_gain_db=round(bgain, 1))
    if not labels:
        shutil.copy(mix, out)
        return info
    chain.append(f"{bed}{''.join(labels)}amix=inputs={len(labels) + 1}:normalize=0:duration=first,"
                 f"atrim=0:{total:.3f}[out]")
    run(["ffmpeg", "-v", "error", "-y", *args, "-filter_complex", ";".join(chain), "-map", "[out]",
         "-c:a", "pcm_f32le", out])
    return info


# ---------------------------------------------------------------- overlay track

def _ease_out_back(x, s=1.7):
    x = min(1.0, max(0.0, x)) - 1
    return 1 + (s + 1) * x ** 3 + s * x ** 2


def layer_state(anim, lt, dur, fade_out=0.0):
    """(scale, alpha, dx, dy) of a layer `lt` seconds after it appears (it lasts `dur`; the last
    `fade_out` seconds fade to transparent)."""
    s, a, dx, dy = 1.0, 1.0, 0, 0
    k = lt * FPS
    if anim in ("pop", "hook", "hook_scrim"):
        if anim == "hook" and k < 6:   # opaque from frame 0 (the feed's first impression), scale pop
            s = 0.9 + 0.1 * _ease_out_back(k / 6, 2.4)
        elif anim == "pop" and k < 4:
            s = 0.86 + 0.14 * _ease_out_back(k / 4)
            a = min(1.0, (k + 1) / 4 * 1.4)
        if anim in ("hook", "hook_scrim"):
            left = (dur - lt) * FPS
            if left < 5:
                a = max(0.0, left / 5)
                dy = -int((5 - left) * 6)
    elif anim == "rise":
        if k < 8:
            dy = int(60 * (1 - _ease_out_back(k / 8, 1.2)))
            a = min(1.0, (k + 1) / 6)
    elif anim == "bob":
        a = min(1.0, max(0.0, (k - 3) / 6))
        ph = math.sin(2 * math.pi * lt / 0.8)
        dx, dy = int(-10 * ph), int(10 * ph)
    elif anim == "shake":   # an 8-frame jolt (a hit), then still
        if k < 8:
            amp = 22 * (1 - k / 8)
            dx, dy = int(amp * math.sin(k * 2.7)), int(amp * math.cos(k * 3.9))
    elif anim == "blink":   # 4 Hz on/off (an alarm)
        a = 1.0 if int(lt * 8) % 2 == 0 else 0.25
    elif anim == "flash":   # full on, then fades over the layer's life (a red hit flash)
        a = max(0.0, 1 - lt / max(dur, 1e-3)) ** 1.5
    if fade_out > 0 and dur - lt < fade_out:
        a *= max(0.0, (dur - lt) / fade_out)
    return round(s, 3), round(a, 2), dx, dy


def _transform(img, bbox, pivot, state):
    s, a, dx, dy = state
    if (s, a, dx, dy) == (1.0, 1.0, 0, 0):
        return img
    out = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    if bbox is None or a <= 0:
        return out
    tile = img.crop(bbox)
    if s != 1.0:
        tile = tile.resize((max(1, int(tile.width * s)), max(1, int(tile.height * s))), Image.BILINEAR)
    if a < 1.0:
        tile.putalpha(tile.getchannel("A").point(lambda v: int(v * a)))
    px, py = pivot
    x = int(px + (bbox[0] - px) * s) + dx
    y = int(py + (bbox[1] - py) * s) + dy
    sx, sy = max(0, -x), max(0, -y)
    tile = tile.crop((sx, sy, min(tile.width, W - x), min(tile.height, H - y)))
    out.alpha_composite(tile, (max(0, x), max(0, y)))
    return out


def build_overlay_track(layers, total, folder):
    """Render every overlay layer into one RGBA PNG sequence (frame i = time i/FPS). A frame whose set
    of (layer, state) repeats one already written is a hard link, so long holds cost nothing."""
    os.makedirs(folder, exist_ok=True)
    n = int(round(total * FPS))
    imgs = []
    for L in layers:
        im = Image.open(L["png"]).convert("RGBA")
        bb = im.getbbox()
        pivot = ((bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2) if bb else (W / 2, H / 2)
        imgs.append((im, bb, pivot))
    blank = os.path.join(folder, "blank.png")
    Image.new("RGBA", (W, H), (0, 0, 0, 0)).save(blank, compress_level=1)
    written = {(): blank}
    for f in range(n):
        t = f / FPS   # same test as overlay's enable='between(t,t0,t1)' on the frame's timestamp
        key = tuple((i, layer_state(L.get("anim"), t - L["t0"], L["t1"] - L["t0"], L.get("fade_out", 0)))
                    for i, L in enumerate(layers) if L["t0"] - 1e-6 <= t <= L["t1"] + 1e-6)
        path = os.path.join(folder, f"{f:05d}.png")
        if key in written:
            os.link(written[key], path)
            continue
        frame = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        for i, st in key:
            im, bb, pivot = imgs[i]
            frame.alpha_composite(_transform(im, bb, pivot, st))
        frame.save(path, compress_level=1)
        written[key] = path
    return os.path.join(folder, "%05d.png"), n


# ---------------------------------------------------------------- segments

def default_output(project, stem):
    """<project>/02 - Export/shorts/<stem>.mp4 -- the kept archive copy (never delete after upload)."""
    return os.path.join(E.project_dir(project), "02 - Export", "shorts", stem + ".mp4")


def resolve_clip(spec, clip):
    if os.path.isabs(clip) or os.path.exists(clip):
        return clip
    proj = E.project_dir(spec["project"])
    for ext in (".MP4", ".mp4", ".MOV", ".mov"):
        p = os.path.join(proj, spec.get("source_dir", "01 - Unedited"), clip + ext)
        if os.path.exists(p):
            return p
    raise FileNotFoundError(clip)


def expand_segments(segments):
    """Jump cuts: a segment with "cuts" becomes several pieces (same crop/grade keyframes, which are
    in source time); every other piece is punched in by "jump_zoom" so the jump reads as a cut."""
    out = []
    for seg in segments:
        cuts = sorted(seg.get("cuts", []))
        if not cuts:
            out.append(seg)
            continue
        edges, t = [], float(seg["in"])
        for a, b in cuts:
            if a > t:
                edges.append((t, float(a)))
            t = max(t, float(b))
        if t < seg["out"]:
            edges.append((t, float(seg["out"])))
        af = seg.get("audio_from")
        for k, (a, b) in enumerate(edges):
            p = copy.deepcopy(seg)
            p.pop("cuts", None)
            p["in"], p["out"] = a, b
            if k % 2 and seg.get("jump_zoom"):
                p["zoom"] = float(seg.get("zoom", 1.0)) * float(seg["jump_zoom"])
            if af:  # the borrowed audio keeps running in step with the picture
                p["audio_from"] = dict(af, **{"in": float(af["in"]) + (a - float(seg["in"]))})
            out.append(p)
    return out


def render_segment(spec, seg, idx, work):
    path = resolve_clip(spec, seg["clip"])
    sw, sh, _ = probe(path)
    tm = TimeMap(seg)
    dur = seg["out"] - seg["in"]
    grade = spec.get("grades", {}).get(seg.get("grade", ""), "")
    vf = ["setpts=PTS-STARTPTS", "scale=out_range=tv"]   # phone clips are full range: convert before the grade
    if seg.get("mode", "crop") == "crop":
        zoom = float(seg.get("zoom", 1.0))
        ch = int(round(sh / zoom / 2)) * 2
        cw = int(round(ch * W / H / 2)) * 2
        track = smooth_track(seg.get("x", 0.5), seg["in"], seg["out"], 1.0)
        xs = [(t, x * sw - cw / 2) for t, x in track]
        ys = [(t, y * sh - ch / 2) for t, y in smooth_track(seg.get("y", 0.5), seg["in"], seg["out"], 1.0)]
        vf.append(f"crop=w={cw}:h={ch}:x='{piecewise_expr(xs, 0, sw - cw)}':y='{piecewise_expr(ys, 0, sh - ch)}'")
        if grade:
            vf.append(grade)
        vf.append(f"scale={W}:{H}:flags=lanczos")
        chain = f"[0:v]{','.join(vf)}"
    else:  # letterbox over a blurred, darkened fill of the same frame
        g = f",{grade}" if grade else ""
        chain = (f"[0:v]setpts=PTS-STARTPTS,scale=out_range=tv{g},split[a][b];"
                 f"[a]scale=-2:{H // 4},crop={W // 4}:{H // 4},boxblur=12:2,eq=brightness=-0.12,"
                 f"scale={W}:{H}[bg];[b]scale={W}:-2:flags=lanczos[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2")
    if tm.ramped:
        chain += "," + tm.setpts()
    chain += f",fps={FPS},setsar=1,format=yuv420p[v]"
    out_dur = tm.out_dur
    nfr = round(out_dur * FPS)
    af = seg.get("audio_from")
    level = 0.0 if tm.ramped else AUDIO_GAIN.get(seg.get("audio", "voice"), 1.0)
    gain_db = float(seg.get("gain_db", 0))
    a_path, extra_in = path, []
    if af:   # voice over B-roll: the sound comes from another clip, at normal speed
        a_path = resolve_clip(spec, af["clip"])
        level = AUDIO_GAIN.get(af.get("audio", "voice"), 1.0)
        gain_db = float(af.get("gain_db", 0))
        extra_in = ["-ss", f"{float(af['in']):.3f}", "-t", f"{out_dur + 0.1:.3f}", "-i", a_path]
    ain = "1:a" if extra_in else "0:a"
    src = af or seg
    clean = "".join(f + "," for f in denoise_filters(src.get("denoise"), src.get("audio", "voice")))
    if has_audio(a_path) and level > 0:
        achain = (f"[{ain}]asetpts=PTS-STARTPTS,aresample={SR},aformat=sample_fmts=fltp:channel_layouts=stereo,"
                  f"{clean}volume={level}*{10 ** (gain_db / 20):.4f},"
                  f"afade=t=in:d=0.012,afade=t=out:st={max(0, out_dur - 0.012):.3f}:d=0.012,"
                  f"apad,atrim=0:{out_dur:.3f}[a]")
    else:
        achain = f"anullsrc=r={SR}:cl=stereo,atrim=0:{out_dur:.3f}[a]"
    script = os.path.join(work, f"seg{idx}.txt")
    with open(script, "w") as f:
        f.write(chain + ";" + achain)
    vout, aout = os.path.join(work, f"seg{idx}.mp4"), os.path.join(work, f"seg{idx}.wav")
    # -reinit_filter 0: keep the graph if frame properties change mid-stream (hw -> sw decode fallback)
    tail = ["-reinit_filter", "0", "-ss", f"{seg['in']:.3f}", "-t", f"{dur:.3f}", "-i", path, *extra_in,
            "-/filter_complex", script,
            "-map", "[v]", "-c:v", "libx264", "-preset", "veryfast", "-crf", "12",
            "-frames:v", str(nfr), vout, "-map", "[a]", "-c:a", "pcm_s16le", aout]
    try:  # hardware HEVC decode is much faster; retry in software if it fails
        run(["ffmpeg", "-v", "error", "-y", *(["-hwaccel", "videotoolbox"] if sys.platform == "darwin" else []), *tail])
    except RuntimeError:
        run(["ffmpeg", "-v", "error", "-y", *tail])
    return vout, aout, nfr / FPS, tm


# ---------------------------------------------------------------- build

def build(spec, out, check=False, check_dir=None):
    work = tempfile.mkdtemp(prefix="short_", dir=spec.get("workdir") or None)
    cache = os.path.join(work, "overlays")
    punch = spec.get("style", "classic") == "punch"
    try:
        segs, t, speech, caps = [], 0.0, [], []
        for i, seg in enumerate(expand_segments(spec["segments"])):
            v, a, d, tm = render_segment(spec, seg, i, work)
            af = seg.get("audio_from") or {}
            subs = [(s, seg["in"], seg["out"], tm) for s in seg.get("subs", [])]
            for s in af.get("subs", []):   # borrowed-clip seconds -> output seconds (audio runs at 1x)
                off = float(af["in"]) - seg["in"]
                subs.append((dict(s, t0=s["t0"] - off, t1=s["t1"] - off), seg["in"], seg["in"] + d, None))
            for s, lo, hi, m in subs:
                a0, a1 = max(s["t0"], lo), min(s["t1"], hi)
                if a1 - a0 < 0.3:
                    continue
                o0, o1 = (t + m(a0), t + m(a1)) if m else (t + a0 - lo, t + a1 - lo)
                kind = s.get("kind", "speech")
                caps.append({"t0": o0, "t1": o1, "text": s["text"], "style": kind, "y": s.get("y")})
                if kind == "speech":
                    speech.append((o0, o1))
            segs.append((v, a, d))
            t += d
        total = t
        for c in spec.get("captions", []):
            caps.append({"t0": c.get("t0", 0), "t1": c.get("t1") if c.get("t1") is not None else total,
                         "text": c["text"], "style": c.get("style", "headline"), "y": c.get("y")})
        vo = []   # [(t, (wav, dur, lufs), cfg)] voiceover lines at output seconds
        for k, v in enumerate(spec.get("voiceover", [])):
            ln = cta_voice_line(spec, dict(CTA_VOICE, **v), work, name=f"vo{k}")
            vo.append((float(v["t"]), ln, v))
            if v.get("caption", True):
                caps.append({"t0": float(v["t"]), "t1": float(v["t"]) + ln[1] + float(v.get("hold", 0.15)),
                             "text": v.get("caption_text", v["text"]), "style": "speech", "y": v.get("y")})
        voiced = sorted(speech + [(t0, t0 + ln[1]) for t0, ln, _ in vo])   # on-camera speech + voiceover

        # overlay track: captions, hook, CTA
        cta = spec.get("cta")
        cta = {} if cta is True else (cta or None)
        cta_t0 = cta_top = t_voice = line = vcfg = None
        if cta is not None:
            vcfg = cta.get("voice", True)
            vcfg = dict(CTA_VOICE, **(vcfg if isinstance(vcfg, dict) else {})) if vcfg is not False else None
            if vcfg:
                line = cta_voice_line(spec, vcfg, work)
            cta_t0, t_voice = cta_timing(total, cta, voiced, line[1] if line else 0)
            cta_top = cta_layout(cta)["top"] / H
        layers = []
        for o in spec.get("overlays", []):   # HUDs, flashes: under the captions
            layers.append({"t0": float(o["t0"]), "t1": float(o["t1"]) if o.get("t1") is not None else total,
                           "png": o["png"], "anim": o.get("anim"), "fade_out": float(o.get("fade_out", 0))})
        for c in caps:
            bottom = float(c.get("y") or spec.get("caption_bottom", CAPTION_BOTTOM))
            if cta_t0 is not None and c["style"] != "headline" and c["t1"] > cta_t0 + 0.05:
                bottom = min(bottom, cta_top - 0.01)   # keep the payoff line readable above the CTA
            if c["style"] == "note" and spec.get("note_style") == "paper":
                png = paper_note_png(c["text"].replace("{", "").replace("}", ""), cache, bottom)
            elif c["style"] == "note" and spec.get("note_style") == "glass":
                png = glass_note_png(c["text"].replace("{", "").replace("}", ""), cache, bottom)
            elif punch and c["style"] != "headline":
                png = punch_caption_png(c["text"], c["style"], cache, bottom)
            else:
                png = caption_png(c["text"].replace("{", "").replace("}", ""), c["style"], cache, bottom)
            layers.append({"t0": c["t0"], "t1": c["t1"], "png": png, "anim": "pop" if punch else None})
        hook = spec.get("hook")
        if hook:
            title, scrim = hook_png(hook, cache)
            h0, h1 = float(hook.get("t0", 0)), float(hook.get("t1", 1.8))
            layers.insert(0, {"t0": h0, "t1": h1, "png": scrim, "anim": "hook_scrim"})
            layers.append({"t0": h0, "t1": h1, "png": title, "anim": "hook"})
        if cta is not None:
            main, arrow = cta_pngs(cta, cache)
            # with a loop dissolve the CTA fades out with it, so the last frame is the clean first one
            xf_ = float(spec.get("loop_xfade", 0) or 0)
            end, fo = (total, xf_) if xf_ > 0 else (total + 1, 0)
            layers.append({"t0": cta_t0, "t1": end, "png": main, "anim": "rise", "fade_out": fo})
            layers.append({"t0": cta_t0 + 0.15, "t1": end, "png": arrow, "anim": "bob", "fade_out": fo})
        pattern, _ = build_overlay_track(layers, total, os.path.join(work, "track"))

        # video: concat (+ loop dissolve) + the overlay track
        inputs, chain = [], []
        for v, _, _ in segs:
            inputs += ["-i", v]
        n = len(segs)
        chain.append("".join(f"[{i}:v]" for i in range(n)) + f"concat=n={n}:v=1:a=0[c0]")
        cur = "c0"
        xf = float(spec.get("loop_xfade", 0) or 0)
        if xf > 0:   # the last xf seconds dissolve into a still of frame 0 -> the loop restart is invisible
            nx, ntot = int(round(xf * FPS)), int(round(total * FPS))
            ramp = f"min(1,N/{max(1, nx - 1)})"
            chain += ["[c0]split=3[lm][lt][lh]",
                      f"[lm]trim=end_frame={ntot - nx},setpts=PTS-STARTPTS[lmm]",
                      f"[lt]trim=start_frame={ntot - nx}:end_frame={ntot},setpts=PTS-STARTPTS[ltt]",
                      f"[lh]trim=end_frame=1,loop=loop={nx - 1}:size=1:start=0,setpts=N/{FPS}/TB[lhh]",
                      f"[ltt][lhh]blend=all_expr='A*(1-{ramp})+B*{ramp}':shortest=1[lx]",
                      "[lmm][lx]concat=n=2:v=1:a=0[c1]"]
            cur = "c1"
        inputs += ["-framerate", str(FPS), "-i", pattern]
        chain.append(f"[{n}:v]format=rgba,setpts=PTS-STARTPTS[ov]")
        chain.append(f"[{cur}][ov]overlay=0:0:eof_action=pass,format=yuv420p[v]")
        vscript = os.path.join(work, "video.txt")
        with open(vscript, "w") as f:
            f.write(";".join(chain))
        video = os.path.join(work, "video.mp4")
        run(["ffmpeg", "-v", "error", "-y", *inputs, "-/filter_complex", vscript, "-map", "[v]",
             "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-profile:v", "high", "-pix_fmt", "yuv420p",
             "-r", str(FPS), "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-color_range", "tv",
             "-g", str(FPS), "-movflags", "+faststart", video])

        # audio: concat source audio, music bed ducked under speech, loudnorm + limiter
        with open(os.path.join(work, "alist.txt"), "w") as f:
            f.writelines(f"file '{a}'\n" for _, a, _ in segs)
        voice = os.path.join(work, "voice.wav")
        run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", os.path.join(work, "alist.txt"),
             "-af", f"atrim=0:{total:.3f},apad,atrim=0:{total:.3f}", "-c:a", "pcm_s16le", voice])
        mix = os.path.join(work, "mix.wav")
        m = spec.get("music")
        fade = float(spec.get("edge_fade", 0.15))
        if m and m.get("file"):
            mf = m["file"] if os.path.isabs(m["file"]) else os.path.join(E.edit_dir(spec["project"]), m["file"])
            base, duck, r = float(m.get("volume", 0.30)), float(m.get("duck", 0.08)), 0.35
            terms = [f"clip(min((t-{a:.2f}+{r})/{r},({b:.2f}+{r}-t)/{r}),0,1)" for a, b in voiced]
            sp = "min(1," + "+".join(terms) + ")" if terms else "0"
            pre = ""
            if m.get("match"):   # Audio Library tracks differ by 15+ LU; level them before `volume`
                from src.editor.render import _track_gain_db
                pre = f"volume={_track_gain_db(mf, {'gain': m.get('gain_db', 0)}):.2f}dB,"
            m_start, m_fade = float(m.get("start", 0) or 0), float(m.get("fade_in", 0) or 0)
            ms_ = int(m_start * 1000)
            enter = f",adelay={ms_}|{ms_}" if ms_ > 0 else ""
            fin = f",afade=t=in:st={m_start:.3f}:d={m_fade:.3f}" if m_fade > 0 else ""
            ms = (f"[1:a]aresample={SR},aformat=sample_fmts=fltp:channel_layouts=stereo,{pre}"
                  f"atrim=0:{max(0.1, total - m_start):.3f},asetpts=N/SR/TB{enter}{fin},apad,atrim=0:{total:.3f},"
                  f"volume='{base}-({base - duck})*{sp}':eval=frame[m];"
                  f"[0:a][m]amix=inputs=2:normalize=0:duration=first,"
                  f"afade=t=in:d={fade},afade=t=out:st={max(0, total - fade):.3f}:d={fade}")
            ascript = os.path.join(work, "audio.txt")
            with open(ascript, "w") as f:
                f.write(ms)
            run(["ffmpeg", "-v", "error", "-y", "-i", voice, "-stream_loop", "-1", "-ss", f"{float(m.get('in', 0)):.3f}",
                 "-i", mf, "-/filter_complex", ascript, "-t", f"{total:.3f}", "-c:a", "pcm_s24le", mix])
        else:
            run(["ffmpeg", "-v", "error", "-y", "-i", voice, "-af",
                 f"afade=t=in:d={fade},afade=t=out:st={max(0, total - fade):.3f}:d={fade}", "-c:a", "pcm_s24le", mix])
        layer_info = None
        if vo or spec.get("sfx"):   # voiceover lines + sfx, before the CTA (which ducks them too)
            mix1 = os.path.join(work, "mix_layers.wav")
            sfx = [dict(x, file=x["file"] if os.path.isabs(x["file"]) else
                        os.path.join(E.edit_dir(spec["project"]), x["file"])) for x in spec.get("sfx", [])]
            layer_info = mix_layers(mix, mix1, voice, speech, vo, sfx, total)
            mix = mix1
        cta_info = None
        if cta is not None:   # bell when the CTA appears + the spoken line, after any speech
            mix2 = os.path.join(work, "mix_cta.wav")
            cta_info = mix_cta_audio(mix, mix2, voice, speech, cta_t0, t_voice, line, cta.get("bell"),
                                     vcfg or {}, total)
            mix = mix2
        from src.editor.render import _loudnorm
        L = spec.get("loudness", {})
        target = f"I={L.get('I', -14)}:TP={L.get('TP', -1.5)}:LRA=11"
        tmp = out + ".part.mp4"
        run(["ffmpeg", "-v", "error", "-y", "-i", video, "-i", mix, "-filter_complex",
             f"[1:a]{_loudnorm(mix, target)},aresample=192000,"
             f"alimiter=limit=0.79:attack=5:release=50:level=false,aresample={SR},aformat=sample_fmts=s16[a]",
             "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "320k", "-ar", str(SR),
             "-t", f"{total:.3f}", "-movflags", "+faststart", tmp])
        os.replace(tmp, out)
        report = measure(out)
        report["shots"] = [round(d, 2) for _, _, d in segs]
        report["longest_shot"] = max(report["shots"])
        if report["longest_shot"] > 3.5:
            report["pace_warning"] = "a shot runs > 3.5 s: cut, punch in or ramp it (target 1-2.5 s)"
        report["captions"] = caps
        if layer_info:
            report["layers"] = layer_info
        if cta_info:
            report["cta"] = cta_info
        print(json.dumps(report, ensure_ascii=False, indent=1))
        if check:
            extra = [(f"note_{k}", (c["t0"] + c["t1"]) / 2)
                     for k, c in enumerate(c for c in caps if c["style"] == "note")]
            if cta_info:   # the CTA fully drawn (after its rise), and the arrow tip over the chip
                extra.append(("cta", min(total - 0.4, cta_t0 + 0.9)))
            check_frames(out, report["duration"], d=check_dir, extra=extra)
        return report
    finally:
        shutil.rmtree(work, ignore_errors=True)


def measure(path):
    w, h, dur = probe(path)
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-af", "ebur128=peak=true",
                        "-f", "null", "-"], capture_output=True, text=True)
    tail = r.stderr[r.stderr.rfind("Summary:"):]
    I = TP = None
    for ln in tail.splitlines():
        ln = ln.strip()
        if ln.startswith("I:"):
            I = float(ln.split()[1])
        elif ln.startswith("Peak:"):
            TP = float(ln.split()[1])
    return {"output": path, "width": w, "height": h, "duration": round(dur, 2), "lufs": I, "true_peak": TP}


def check_frames(path, dur, n=8, d=None, extra=()):
    """Full-size frames + a phone-size sheet (~360 px wide each, unsafe zones shaded) + a 1 fps sheet.
    `extra` [(name, t)] adds full-size frames named frame_<name>.jpg (each note plate, the CTA)."""
    d = d or os.path.splitext(path)[0] + "_check"
    os.makedirs(d, exist_ok=True)
    for name, t in extra:
        run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", path, "-frames:v", "1", "-q:v", "2",
             os.path.join(d, f"frame_{name}.jpg")])
    thumbs = []
    for i in range(n):
        t = dur * (i + 0.5) / n
        fp = os.path.join(d, f"frame_{i:02d}.jpg")
        run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", path, "-frames:v", "1", "-q:v", "2", fp])
        im = Image.open(fp).convert("RGBA")
        shade = Image.new("RGBA", im.size, (0, 0, 0, 0))
        sd = ImageDraw.Draw(shade)
        for box in ([0, 0, W, SAFE["top"]], [0, H - SAFE["bottom"], W, H],
                    [W - SAFE["right"], SAFE["top"], W, H - SAFE["bottom"]]):
            sd.rectangle(box, fill=(255, 0, 0, 60))
        x0, y0, x1, y1 = RELATED_CHIP   # where YouTube draws the Related-video link
        sd.rectangle([W * x0, H * y0, W * x1, H * y1], outline=(0, 255, 255, 200), width=6)
        thumbs.append(Image.alpha_composite(im, shade).convert("RGB").resize((360, 640), Image.LANCZOS))
    sheet = Image.new("RGB", (360 * 4 + 30, 640 * ((n + 3) // 4) + 10 * ((n + 3) // 4)), "white")
    for i, th in enumerate(thumbs):
        sheet.paste(th, ((i % 4) * 370, (i // 4) * 650))
    sheet.save(os.path.join(d, "phone_sheet.jpg"), quality=88)
    rows = max(1, math.ceil(dur / 8))
    run(["ffmpeg", "-v", "error", "-y", "-i", path, "-vf", f"fps=1,scale=216:384,tile=8x{rows}",
         "-frames:v", "1", os.path.join(d, "sheet_1fps.jpg")])
    print(f"check frames: {d}")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("spec")
    ap.add_argument("--out")
    ap.add_argument("--check", action="store_true", help="write full-size + phone-size check frames")
    a = ap.parse_args()
    with open(a.spec, encoding="utf-8") as f:
        spec = json.load(f)
    stem = os.path.splitext(os.path.basename(a.spec))[0]
    out = a.out or spec.get("output")
    if not out:
        if not spec.get("project"):
            sys.exit("no output path (spec 'project', spec 'output' or --out)")
        out = default_output(spec["project"], stem)
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    check_dir = os.path.join(os.path.dirname(os.path.abspath(a.spec)), stem + "_check")
    build(spec, os.path.abspath(out), check=a.check, check_dir=check_dir)


if __name__ == "__main__":
    main()
