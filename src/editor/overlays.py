"""Full-frame RGBA overlays (subtitles, title cards, place tags) drawn with Pillow.

This ffmpeg build has no drawtext/subtitles filter, so text is pre-rendered to PNGs the
size of the output frame and composited with the `overlay` filter.
"""
import hashlib
import os
import threading
import re
from PIL import Image, ImageDraw, ImageFilter, ImageFont

# Bump when the look of any overlay changes: invalidates cached PNGs and rendered segments.
VERSION = 7  # 7: clause-aware caption wrap

_REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SUB_FONTS = ["/System/Library/Fonts/STHeiti Medium.ttc",
             "/System/Library/Fonts/Hiragino Sans GB.ttc",
             "/System/Library/Fonts/Supplemental/Arial Unicode.ttf"]
TITLE_FONTS = [os.path.join(_REPO, "assets/fonts/heavy.otf")] + SUB_FONTS


_NOTDEF = {}

# 9:16 canvas (EDL "canvas": "9:16"): text stays clear of the YouTube mobile UI -- the bottom ~15 %
# (title / channel / progress bar) and the right-hand button column (~12 % of the width).
V_LEFT, V_RIGHT = 0.06, 0.88        # usable x span (fractions of W)
V_TOP = 0.085                       # tags start here (fraction of H), below the top bar
V_CAPTION_BOTTOM = 0.80             # notes / captions end here: lower third, above the bottom UI
V_LAYOUT = 3                        # bump when a 9:16 layout changes: invalidates portrait PNGs + segments only


def _portrait(w, h):
    return h > w


def _dims(w, h):
    """Size part of an overlay cache key (portrait keys carry V_LAYOUT; landscape keys never change)."""
    return f"{w}x{h}v{V_LAYOUT}" if _portrait(w, h) else f"{w}x{h}"


def _glyph(font, ch):
    m = font.getmask(ch)
    return (m.size, bytes(m))


def _covers(font, path, text):
    """True if `font` has a real glyph for every non-ASCII char in `text` (missing glyphs render
    as the .notdef box, e.g. Vietnamese Cơm Tấm / Phở in STHeiti)."""
    chars = {c for c in text if ord(c) > 127 and not c.isspace()}
    if not chars:
        return True
    key = (path, font.size)
    if key not in _NOTDEF:
        _NOTDEF[key] = _glyph(font, "\U000F0000")   # private-use char -> .notdef
    nd = _NOTDEF[key]
    return all(_glyph(font, c) != nd for c in chars)


def _font(paths, size, text=""):
    """First font in `paths` that loads and (when `text` is given) covers all its characters."""
    first = None
    for p in paths:
        try:
            f = ImageFont.truetype(p, size)
        except Exception:
            continue
        first = first or f
        if not text or _covers(f, p, text):
            return f
    return first or ImageFont.load_default()


def _wrap(draw, text, font, max_w):
    """Wrap a caption. If it needs more than one line, break at clause punctuation (，、；：) first so a
    line never ends mid-word (creator, 2026-10-01: "上 / 课"); fall back to the char wrap per clause."""
    if draw.textlength(text, font=font) <= max_w:
        return [text]
    clauses, cur = [], ""
    for ch in text:
        cur += ch
        if ch in "，、；：,;":
            clauses.append(cur); cur = ""
    if cur:
        clauses.append(cur)
    if len(clauses) > 1 and all(draw.textlength(c, font=font) <= max_w for c in clauses):
        lines, line = [], ""
        for c in clauses:
            if line and draw.textlength(line + c, font=font) > max_w:
                lines.append(line); line = c
            else:
                line += c
        lines.append(line)
        return [l.rstrip("，、；：,;") if i < len(lines) - 1 else l for i, l in enumerate(lines)]
    return _wrap_chars(draw, text, font, max_w)


_NO_START = set("》）」』】〉，。、；：！？…”’)]}.,;:!?%")
_NO_END = set("《（「『【〈“‘([{")


def _wrap_chars(draw, text, font, max_w):
    """Greedy wrap that works for CJK (no spaces) and Latin words alike."""
    lines, cur = [], ""
    for ch in text:
        if draw.textlength(cur + ch, font=font) > max_w and cur:
            # keep a "（译文）" gloss whole: an English line + its Chinese translation wraps as two
            # lines, not "…City Hall（马上路过" / "帕萨迪纳市政厅）"
            gl = cur.rfind("（")
            if gl > 0 and "）" not in cur[gl:]:
                lines.append(cur[:gl].rstrip()); cur = cur[gl:] + ch
                continue
            # kinsoku: a line never starts with closing punctuation (》）」，。) nor ends with an opening one
            # (《（「): carry the char before it along ("《金刚 / 》和…" read badly on the 9:16 chips)
            if ch in _NO_START and len(cur) > 1:
                lines.append(cur[:-1]); cur = cur[-1] + ch
                continue
            if cur[-1] in _NO_END and len(cur) > 1:
                lines.append(cur[:-1]); cur = cur[-1] + ch
                continue
            # don't split an ASCII word if we can back up to a space
            cut = cur.rfind(" ") if ch.isascii() and ch != " " else -1
            if cut > 0:
                lines.append(cur[:cut]); cur = cur[cut + 1:] + ch
            else:
                lines.append(cur); cur = ch
        else:
            cur += ch
    if cur:
        lines.append(cur)
    return lines


def _cjk(ch):
    return ord(ch) >= 0x2E80


def _wrap_balanced(draw, text, font, max_w):
    """9:16 caption wrap: the fewest lines that fit, then the most even ones, breaking after clause
    punctuation (or before a "（" gloss) where possible; never inside a Latin word or number, never between a
    number and the CJK unit after it (4000英尺, 1976年), kinsoku as in _wrap_chars. A line-end ，、；： is
    dropped like _wrap does. "\n" in the text forces a break. Narrow portrait chips made the greedy wrap
    split words ("巨 / 浪", "4000英 / 尺")."""
    if "\n" in text:
        return [ln for part in text.split("\n") for ln in _wrap_balanced(draw, part, font, max_w)]
    if draw.textlength(text, font=font) <= max_w:
        return [text]
    n, em = len(text), font.size
    soft = "，、；：,;。！？"
    inside, depth = [False] * (n + 1), 0     # no break inside a short 《title》 / “quote” / （gloss）
    pairs = {"《": "》", "“": "”", "（": "）", "(": ")"}
    stack = []
    for k, ch in enumerate(text):
        if ch in pairs:
            stack.append((k, pairs[ch]))
        elif stack and ch == stack[-1][1]:
            a, _ = stack.pop()
            if k - a <= 12:
                for m in range(a + 1, k + 1):
                    inside[m] = True

    def shown(i, j):
        ln = text[i:j].strip()
        return ln.rstrip("，、；：,;") if j < n else ln

    def brk(j):   # cost of breaking between text[j-1] and text[j]; None = not allowed
        a, b = text[j - 1], text[j]
        if b in _NO_START or a in _NO_END or inside[j]:
            return None
        if a.isalnum() and b.isalnum() and not (_cjk(a) and _cjk(b)):
            if not (_cjk(a) or _cjk(b)) or a.isdigit():
                return None   # inside a Latin word / number, or number + its unit
        if a in soft:
            return 0.0
        if b in "（(" or a in "）)":
            return 1.0
        if a == " " or b == " ":
            return 25.0                      # Latin-CJK seam ("Kalalau 步道"): fine, not ideal
        return 80.0                          # mid-phrase: worse than one more line
    INF = float("inf")
    best = [(INF, 0, -1)] * (n + 1)     # (cost, lines, prev)
    best[0] = (0.0, 0, -1)
    for j in range(1, n + 1):
        bj = 0.0 if j == n else brk(j)
        if bj is None:
            continue
        for i in range(j - 1, -1, -1):
            if best[i][0] == INF:
                continue
            wd = draw.textlength(shown(i, j), font=font)
            if wd > max_w:
                if draw.textlength(text[i:j], font=font) > max_w * 1.6:
                    break
                continue
            slack = (max_w - wd) / em
            c = best[i][0] + bj + 40.0 + slack * slack * (0.1 if j == n else 0.3)
            if c < best[j][0]:
                best[j] = (c, best[i][1] + 1, i)
    if best[n][0] == INF:
        return _wrap_chars(draw, text, font, max_w)
    cuts, j = [], n
    while j > 0:
        i = best[j][2]
        cuts.append((i, j))
        j = i
    return [shown(i, j) for i, j in reversed(cuts)]


def _dotted_parts(text):
    """'可爱岛 · 从海上看群崖' -> ['可爱岛', '从海上看群崖'] (None when there is no middle dot)."""
    if "·" not in text:
        return None
    return [p.strip() for p in text.split("·")]


def _text_dotted(d, xy, text, font, fill, anchor="la", **kw):
    """Draw text whose ' · ' separators get an even gap on both sides (the CJK fonts' · hugs the left).
    Returns the drawn width. Only 'la' / 'lm' anchors."""
    parts = _dotted_parts(text)
    if not parts:
        d.text(xy, text, font=font, fill=fill, anchor=anchor, **kw)
        return d.textlength(text, font=font)
    size = font.size
    gap, r = size * 0.36, max(2, size * 0.075)
    x, y = xy
    bb = d.textbbox((0, 0), "中", font=font, anchor=anchor)
    cy = y + (bb[1] + bb[3]) / 2
    for k, p in enumerate(parts):
        if k:
            x += gap
            d.ellipse([x, cy - r, x + 2 * r, cy + r], fill=fill)
            x += 2 * r + gap
        d.text((x, y), p, font=font, fill=fill, anchor=anchor, **kw)
        x += d.textlength(p, font=font)
    return x - xy[0]


def _len_dotted(d, text, font):
    parts = _dotted_parts(text)
    if not parts:
        return d.textlength(text, font=font)
    size = font.size
    return sum(d.textlength(p, font=font) for p in parts) + (len(parts) - 1) * (size * 0.72 + 2 * max(2, size * 0.075))


def _cached(cache_dir, key, render):
    os.makedirs(cache_dir, exist_ok=True)
    path = os.path.join(cache_dir, hashlib.sha1(f"{VERSION}|{key}".encode()).hexdigest()[:16] + ".png")
    if not os.path.exists(path):
        # atomic: two render workers (or a preview and a final render) can ask for the same overlay at once, and the
        # second one must never hand ffmpeg a half-written PNG (128 final render, 11/15: "Invalid data found")
        tmp = f"{path}.{os.getpid()}.{threading.get_ident()}.tmp.png"
        render().save(tmp)
        os.replace(tmp, path)
    return path


NOTE_COLOR = (255, 226, 130, 255)
NARRATION_COLOR = (214, 236, 255, 255)  # AI narration captions: speech size, a cool tint so they read as the narrator, not a person


PAPER_NOTE = {"bg": (246, 238, 218, 236), "fg": (28, 40, 70, 255), "bar": (191, 13, 62, 255)}


def _note_paper_layout(d, text, w, h):
    if _portrait(w, h):   # phone-sized chip; the whole chip fits the safe x span
        size = int(w * 0.05)
        f = _font(SUB_FONTS, size, text)
        lines = _wrap_balanced(d, text, f, w * (V_RIGHT - V_LEFT) - size * 1.9)
    else:
        size = int(h * 0.042)
        f = _font(SUB_FONTS, size, text)
        lines = _wrap(d, text, f, w * 0.80)
    lh = int(size * 1.32)
    padx, pady, bar = int(size * 0.62), int(size * 0.34), max(4, int(size * 0.11))
    tw = max(d.textlength(ln, font=f) for ln in lines)
    bw = int(tw + 2 * padx + bar + size * 0.32)
    bh = int(lh * len(lines) - (lh - size) + 2 * pady)
    return size, f, lines, lh, padx, pady, bar, bw, bh


def _note_paper(text, w, h, pos):
    """Editor note as a cream paper chip (navy text, Texas-red bar on the left, soft shadow): creator found
    the yellow notes odd (ep 110 review #32, 2026-10-20); the critic sub-agent picked this over dark/white boxes."""
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    size, f, lines, lh, padx, pady, bar, bw, bh = _note_paper_layout(d, text, w, h)
    if _portrait(w, h):   # left-aligned with the place tag, in the lower third
        x0 = int(w * V_LEFT)
        y0 = int(h * 0.16) if pos == "top" else int(h * V_CAPTION_BOTTOM) - bh
    else:
        x0 = (w - bw) // 2
        y0 = int(h * 0.06) if pos == "top" else h - int(h * 0.07) - bh
    r = int(size * 0.28)
    sh = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([x0, y0 + int(h * 0.004), x0 + bw, y0 + bh + int(h * 0.004)], radius=r,
                                          fill=(0, 0, 0, 70))
    im = Image.alpha_composite(im, sh.filter(ImageFilter.GaussianBlur(h * 0.012)))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([x0, y0, x0 + bw, y0 + bh], radius=r, fill=PAPER_NOTE["bg"])
    bx = x0 + int(size * 0.32)
    d.rounded_rectangle([bx, y0 + int(pady * 0.9), bx + bar, y0 + bh - int(pady * 0.9)], radius=bar // 2,
                        fill=PAPER_NOTE["bar"])
    tx = bx + bar + padx
    y = y0 + pady
    for ln in lines:
        d.text((tx, y - int(size * 0.06)), ln, font=f, fill=PAPER_NOTE["fg"])
        y += lh
    return im


# --- "glass" notes (default from ep 124, 2026-11-09) -------------------------------------------------
# The creator called the cream chip + red bar 「太丑」 (124). Three designs were compared on real 124 frames
# (thin-rule serif caption, frosted glass, big-year numerals); a blind viewer and the director both picked
# the frosted glass: a rounded pane that blurs the video behind it (render.py crops + gblurs that region),
# a dark tint, a hairline light edge and PingFang SC Semibold in white. It stays readable over bright neon
# and dark streets alike, and it doesn't cover the picture with a flat colour.
GLASS_VERSION = 1       # bump when the glass look changes (it is part of the segment cache key)
GLASS_NOTE = {"tint": (14, 16, 22, 150), "edge": (255, 255, 255, 60), "fg": (255, 255, 255, 250),
              "blur": 0.028}   # blur sigma as a share of the frame height
_A8 = "/System/Library/AssetsV2/com_apple_MobileAsset_Font8/*/AssetData/"


def _sys_face(pattern, index):
    import glob as _g
    hits = sorted(_g.glob(pattern))
    return (hits[0], index) if hits else None


GLASS_FONTS = [x for x in (_sys_face(_A8 + "PingFang.ttc", 11),                        # PingFang SC Semibold
                           _sys_face("/System/Library/Fonts/PingFang.ttc", 11),
                           _sys_face("/System/Library/Fonts/Hiragino Sans GB.ttc", 1))  # W6
               if x] + [(p, 0) for p in SUB_FONTS]


def _face(specs, size, text=""):
    first = None
    for p, i in specs:
        try:
            f = ImageFont.truetype(p, size, index=i)
        except Exception:
            continue
        first = first or f
        if not text or _covers(f, f"{p}#{i}", text):
            return f
    return first or ImageFont.load_default()


def _note_glass_layout(d, text, w, h):
    if _portrait(w, h):
        size = int(w * 0.05)
        f = _face(GLASS_FONTS, size, text)
        lines = _wrap_balanced(d, text, f, w * (V_RIGHT - V_LEFT) - size * 1.7)
    else:
        size = int(h * 0.044)
        f = _face(GLASS_FONTS, size, text)
        lines = _wrap(d, text, f, w * 0.80)
    lh = int(size * 1.36)
    padx, pady = int(size * 0.8), int(size * 0.42)
    tw = max(d.textlength(ln, font=f) for ln in lines)
    bw = int(tw + 2 * padx)
    bh = int(lh * len(lines) - (lh - size * 1.18) + 2 * pady)
    return size, f, lines, lh, padx, pady, bw + bw % 2, bh + bh % 2


def glass_box(text, w, h, pos="bottom"):
    """(x, y, bw, bh, radius) of a glass note pane in the frame; x/y/bw/bh even (yuv420 crops)."""
    d = ImageDraw.Draw(Image.new("RGBA", (8, 8)))
    size, f, lines, lh, padx, pady, bw, bh = _note_glass_layout(d, text, w, h)
    if _portrait(w, h):
        x0 = int(w * V_LEFT)
        y0 = int(h * 0.16) if pos == "top" else int(h * V_CAPTION_BOTTOM) - bh
    else:
        x0 = (w - bw) // 2
        y0 = int(h * 0.06) if pos == "top" else h - int(h * 0.07) - bh
    return x0 - x0 % 2, y0 - y0 % 2, bw, bh, int(min(bh / 2, size * 0.55))


def glass_blur_sigma(h):
    return max(4.0, round(h * GLASS_NOTE["blur"], 1))


def _rounded_mask(bw, bh, r, ss=4):
    m = Image.new("L", (bw * ss, bh * ss), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, bw * ss - 1, bh * ss - 1], radius=r * ss, fill=255)
    return m.resize((bw, bh), Image.LANCZOS)


def glass_mask(text, w, h, cache_dir, pos="bottom"):
    """Pane-sized greyscale mask (rounded corners) for the blurred patch behind a glass note."""
    x0, y0, bw, bh, r = glass_box(text, w, h, pos)
    return _cached(cache_dir, f"glassmask|{GLASS_VERSION}|{bw}x{bh}r{r}", lambda: _rounded_mask(bw, bh, r))


def _note_glass(text, w, h, pos, blur_bg=None):
    """Tint, edge, soft shadow and text of a glass note (full-frame RGBA). The blur itself is done by the
    renderer under this PNG; pass `blur_bg` (a frame) to bake it in for stills and mock-ups."""
    from PIL import ImageChops
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    size, f, lines, lh, padx, pady, bw, bh = _note_glass_layout(d, text, w, h)
    x0, y0, _, _, r = glass_box(text, w, h, pos)
    mask = Image.new("L", (w, h), 0)
    mask.paste(_rounded_mask(bw, bh, r), (x0, y0))
    sh = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([x0, y0 + int(h * 0.004), x0 + bw, y0 + bh + int(h * 0.006)], radius=r,
                                          fill=(0, 0, 0, 80))
    sh = sh.filter(ImageFilter.GaussianBlur(h * 0.01))
    sh.putalpha(ImageChops.multiply(sh.getchannel("A"), ImageChops.invert(mask)))  # shadow outside the pane only
    im = Image.alpha_composite(im, sh)
    if blur_bg is not None:
        bg = blur_bg.convert("RGBA").resize((w, h)).filter(ImageFilter.GaussianBlur(glass_blur_sigma(h)))
        im.paste(bg, (0, 0), mask)
    tint = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    tint.paste(Image.new("RGBA", (w, h), GLASS_NOTE["tint"]), (0, 0), mask)
    im = Image.alpha_composite(im, tint)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([x0, y0, x0 + bw - 1, y0 + bh - 1], radius=r, outline=GLASS_NOTE["edge"],
                        width=max(1, int(h * 0.0012)))
    y = y0 + pady
    for ln in lines:
        if _portrait(w, h):
            d.text((x0 + padx, y - int(size * 0.08)), ln, font=f, fill=GLASS_NOTE["fg"])
        else:
            d.text((x0 + bw / 2, y - int(size * 0.08)), ln, font=f, fill=GLASS_NOTE["fg"], anchor="ma")
        y += lh
    return im


# --- "title" notes: 片头字 (default from 2026-11-10) ------------------------------------------------------
# The creator called the dark glass pane 「黑色底还是有点丑」 (124). A 4-member design panel mocked four
# directions on real 124/125 frames (124/02 - Export/edit/label_options/options.html + SPEC.md); he picked
# 「片头字」: one line of warm-white Songti SC Bold, no plate, no outline, like a documentary title. It is held
# up by layered soft shadows (edgeless feathered darkening, glyph halo, drop + contact shadow) and the video
# under it is blurred through the same feathered mask (render.py: crop -> gblur -> alphamerge). The year
# (1908年 / 1990年代 / 100年前) or the label before 「：」 is champagne; a label gets a champagne hairline
# separator: 「广播 │ 不要停留，不要拍照」. Serif notes vs the sans speech captions = editor's voice vs his voice.
TITLE_VERSION = 4       # bump when the title-note / title-tag look changes (part of the segment cache key)
TITLE_NOTE = {"size": 0.052, "track": 0.04, "grow": 0.0009, "top": 0.062, "max_w": 0.80, "lead": 1.42,
              "fg": (255, 251, 244), "accent": (244, 216, 164), "hair": (236, 206, 150),
              "sep_w": 1.0, "sep_h": 0.70, "hair_w": 0.0022,
              "scrim": ((8, 10, 14), 0.48, 0.07, 0.034, 0.06, 0.050),   # colour, alpha, pad x, pad y, radius, sigma
              "halo": ((6, 8, 12), 0.60, 0.018), "drop": (0.72, 0.0030, 0.0040), "contact": (0.80, 0.0011),
              "blur": 0.012}    # all lengths are fractions of the short frame side (H in 16:9)
TITLE_NOTE_FONTS = [("/System/Library/Fonts/Supplemental/Songti.ttc", 1)] + GLASS_FONTS   # Songti SC Bold
_SEP = "\x00"


def _title_parse(text, accent, fg):
    """-> [(char, rgb)]: the label (before 「：」, 1-8 chars) or else the first year-like token in accent."""
    import re
    for sep in ("：", ":"):
        a, _, b = text.partition(sep)
        if b.strip() and 1 <= len(a) <= 8 and not a[-1:].isdigit():   # "6:28" is a time, not a label
            return [(c, accent) for c in a] + [(_SEP, None)] + [(c, fg) for c in b.lstrip()]
    chars = [(c, fg) for c in text]
    m = re.search(r"\d{2,4}年(?:代|前)?", text)
    if m:
        for i in range(m.start(), m.end()):
            chars[i] = (text[i], accent)
    return chars


def _title_adv(d, ch, f, sep_w):
    return sep_w * f.size if ch == _SEP else d.textlength(ch, font=f)


def _title_width(d, chars, f, tr, sep_w):
    return sum(_title_adv(d, c, f, sep_w) for c, _ in chars) + tr * max(0, len(chars) - 1)


def _title_lines(d, chars, f, tr, max_w, sep_w):
    """One line, or two balanced lines (prefer a break after ，、；/ the label separator). A "\n" in the text
    forces the break."""
    nl = next((i for i, c in enumerate(chars) if c[0] == "\n"), None)
    if nl is not None:
        return [chars[:nl], chars[nl + 1:]]
    if _title_width(d, chars, f, tr, sep_w) <= max_w or len(chars) < 8:
        return [chars]
    n, best, bi = len(chars), None, len(chars) // 2
    latin = lambda c: c.isascii() and c.isalnum()
    for i in range(4, n - 3):
        a, b = chars[i - 1][0], chars[i][0]
        if b in "，、。；：！？”）" or (a.isdigit() and b.isdigit()) or (latin(a) and latin(b)):
            continue   # no line may start with closing punctuation; never split a number or a Latin word (CD / S, 128)
        score = abs(i - n / 2) - (6 if a in "，、；" + _SEP else 0) - (1 if b == " " else 0)
        if best is None or score < best:
            best, bi = score, i
    first, second = chars[:bi], chars[bi:]
    if second and second[0][0] in (_SEP, " "):
        second = second[1:]
    while first and first[-1][0] == " ":
        first = first[:-1]
    return [first, second]


def _ink_layers(mask, deco, colr, u, k, spec, scrim=None, scrim_alpha=None):
    """The title look: [feathered scrim] + glyph halo + drop + contact shadow + type (+ champagne deco)."""
    def lay(m, rgb, a):
        L = Image.new("RGBA", m.size, rgb + (0,))
        L.putalpha(m.point(lambda p: int(p * a)))
        return L
    blur = lambda im, r: im.filter(ImageFilter.GaussianBlur(r))
    w, h = mask.size
    ink = mask.copy()
    ink.paste(255, (0, 0), deco)
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    if scrim is not None:
        out = Image.alpha_composite(out, lay(scrim, spec["scrim"][0], scrim_alpha or spec["scrim"][1]))
    hc, ha, hr = spec["halo"]
    out = Image.alpha_composite(out, lay(blur(ink, hr * u), hc, ha))
    da, doff, dbl = spec["drop"]
    sh = Image.new("L", (w, h), 0)
    sh.paste(ink, (0, max(1, int(round(doff * u)))))
    out = Image.alpha_composite(out, lay(blur(sh, dbl * u), (0, 0, 0), da))
    ca, cbl = spec["contact"]
    out = Image.alpha_composite(out, lay(blur(ink, max(0.8, cbl * u)), (0, 0, 0), ca))
    body = colr.filter(ImageFilter.MaxFilter(k)).convert("RGBA")
    body.putalpha(mask)
    out = Image.alpha_composite(out, body)
    return Image.alpha_composite(out, lay(deco, spec["hair"], 1.0))


_TITLE_MEMO = {}


def _note_title_layers(text, w, h, pos):
    """-> (overlay RGBA full frame, feathered scrim L full frame, glyph top y). Memoised: the renderer asks
    for the box, the mask and the PNG of the same note one after another."""
    key = (text, w, h, pos)
    if key in _TITLE_MEMO:
        return _TITLE_MEMO[key]
    S = TITLE_NOTE
    u = min(w, h)
    v = _portrait(w, h)
    f = _face(TITLE_NOTE_FONTS, int(round(S["size"] * u)), text)
    tr = S["track"] * f.size
    d = ImageDraw.Draw(Image.new("L", (8, 8)))
    cx = w * (V_LEFT + V_RIGHT) / 2 if v else w / 2
    max_w = w * (V_RIGHT - V_LEFT) if v else w * S["max_w"]
    lines = _title_lines(d, _title_parse(text, S["accent"], S["fg"]), f, tr, max_w, S["sep_w"])
    lh = f.size * S["lead"]
    asc = d.textbbox((0, 0), "中", font=f, anchor="la")
    if pos == "top":
        y = h * (0.16 if v else S["top"])
    else:   # bottom: the last line's glyph bottom sits where the glass pane's bottom edge did
        bottom = h * V_CAPTION_BOTTOM if v else h - h * 0.07
        y = bottom - (len(lines) - 1) * lh - asc[3]
    mask = Image.new("L", (w, h), 0)
    colr = Image.new("RGB", (w, h), (0, 0, 0))
    deco = Image.new("L", (w, h), 0)
    dm, dc, dd = ImageDraw.Draw(mask), ImageDraw.Draw(colr), ImageDraw.Draw(deco)
    x0s, x1s = [], []
    for ln in lines:
        lw = _title_width(d, ln, f, tr, S["sep_w"])
        x = cx - lw / 2
        x0s.append(x)
        x1s.append(x + lw)
        for ch, col in ln:
            a = _title_adv(d, ch, f, S["sep_w"])
            if ch == _SEP:
                mx, my = x + a / 2, y + (asc[1] + asc[3]) / 2
                hh, hw = S["sep_h"] * f.size / 2, max(1, round(S["hair_w"] * u))
                dd.rectangle([mx - hw / 2, my - hh, mx + hw / 2, my + hh], fill=235)
            else:
                dm.text((x, y), ch, font=f, fill=255, anchor="la")
                dc.text((x, y), ch, font=f, fill=col, anchor="la")
            x += a + tr
        y += lh
    # light stroke thickening: Songti's thin horizontals survive the phone downscale and busy neon
    k = max(3, int(round(S["grow"] * u)) * 2 + 1)
    mask = mask.filter(ImageFilter.MaxFilter(k)).filter(ImageFilter.GaussianBlur(0.6 * u / 1080))
    gb = mask.getbbox() or (int(cx), int(y), int(cx) + 1, int(y) + 1)
    _, _, px, py, rr, sg = S["scrim"]
    scrim = Image.new("L", (w, h), 0)
    ImageDraw.Draw(scrim).rounded_rectangle([min(x0s) - px * u, gb[1] - py * u, max(x1s) + px * u, gb[3] + py * u],
                                            radius=rr * u, fill=255)
    scrim = scrim.filter(ImageFilter.GaussianBlur(sg * u))
    out = _ink_layers(mask, deco, colr, u, k, S, scrim)
    if len(_TITLE_MEMO) > 3:
        _TITLE_MEMO.clear()
    _TITLE_MEMO[key] = (out, scrim, gb[1])
    return _TITLE_MEMO[key]


def title_note_box(text, w, h, pos="bottom"):
    """(x, y, bw, bh, 0): the region whose video is blurred under a title note (the feathered scrim's
    extent); x/y/bw/bh even and inside the frame (yuv420 crops)."""
    _, scrim, _ = _note_title_layers(text, w, h, pos)
    x0, y0, x1, y1 = scrim.point(lambda p: 255 if p > 2 else 0).getbbox() or (0, 0, 2, 2)
    x0, y0 = x0 - x0 % 2, y0 - y0 % 2
    x1, y1 = min(w - w % 2, x1 + x1 % 2), min(h - h % 2, y1 + y1 % 2)
    return x0, y0, x1 - x0, y1 - y0, 0


def title_note_mask(text, w, h, cache_dir, pos="bottom"):
    """Box-sized greyscale feathered mask for the blurred patch under a title note."""
    x, y, bw, bh, _ = title_note_box(text, w, h, pos)
    return _cached(cache_dir, f"titlemask|{TITLE_VERSION}|{text}|{_dims(w, h)}|{pos}",
                   lambda: _note_title_layers(text, w, h, pos)[1].crop((x, y, x + bw, y + bh)))


def title_blur_sigma(w, h):
    return max(3.0, round(min(w, h) * TITLE_NOTE["blur"], 1))


def _note_title(text, w, h, pos, blur_bg=None):
    """Full-frame RGBA of a title note. The renderer blurs the video under it; pass `blur_bg` (a frame)
    to bake the blur in for stills and mock-ups."""
    out, scrim, _ = _note_title_layers(text, w, h, pos)
    if blur_bg is None:
        return out
    bg = blur_bg.convert("RGBA").resize((w, h))
    bl = bg.filter(ImageFilter.GaussianBlur(title_blur_sigma(w, h)))
    return Image.alpha_composite(Image.composite(bl, bg, scrim), out)


def _place_tag_title(text, w, h, pos="tl"):
    """Place/time tag in the title-note voice: a short champagne rule, then warm-white Songti SC Bold, no pill."""
    S = TITLE_NOTE
    u = min(w, h)
    v = _portrait(w, h)
    f = _face(TITLE_NOTE_FONTS, int(round((0.042 if v else 0.038) * u)), text)
    tr = 0.06 * f.size
    d = ImageDraw.Draw(Image.new("L", (8, 8)))
    tw = sum(d.textlength(c, font=f) for c in text) + tr * max(0, len(text) - 1)
    pin = _pin_img("⏰" if is_time_tag(text) else "📍", f.size)   # times ⏰, places 📍, no rule (creator 11/11)
    rule, gap = (pin.width, 0.30 * f.size) if pin else (0.030 * u, 0.42 * f.size)
    x = int(w * V_LEFT) if v else int(w * 0.04)
    y = int(h * V_TOP) if v else int(h * 0.05)
    if pos == "tr":
        x = int(w * (0.94 if v else 0.96) - (rule + gap + tw))
    asc = d.textbbox((0, 0), "中", font=f, anchor="la")
    mask = Image.new("L", (w, h), 0)
    colr = Image.new("RGB", (w, h), (0, 0, 0))
    deco = Image.new("L", (w, h), 0)
    my = y + (asc[1] + asc[3]) / 2
    t = max(2, round(0.0026 * u))
    if not pin:
        ImageDraw.Draw(deco).rectangle([x, my - t / 2, x + rule, my + t / 2], fill=255)
    tx = x + rule + gap
    dm, dc = ImageDraw.Draw(mask), ImageDraw.Draw(colr)
    for ch in text:
        dm.text((tx, y), ch, font=f, fill=255, anchor="la")
        dc.text((tx, y), ch, font=f, fill=S["fg"], anchor="la")
        tx += d.textlength(ch, font=f) + tr
    k = max(3, int(round(S["grow"] * u)) * 2 + 1)
    mask = mask.filter(ImageFilter.MaxFilter(k)).filter(ImageFilter.GaussianBlur(0.6 * u / 1080))
    gb = mask.getbbox() or (x, y, x + 2, y + 2)
    scrim = Image.new("L", (w, h), 0)
    ImageDraw.Draw(scrim).rounded_rectangle([x - 0.04 * u, gb[1] - 0.026 * u, gb[2] + 0.04 * u, gb[3] + 0.026 * u],
                                            radius=0.04 * u, fill=255)
    scrim = scrim.filter(ImageFilter.GaussianBlur(0.030 * u))
    out = _ink_layers(mask, deco, colr, u, k, S, scrim, 0.42)
    if pin:
        out.alpha_composite(pin, (x, int(my - pin.height / 2)))
    return out


_TIME_TAG = re.compile(r"^(?:前一天|第二天|当天)?(清晨|早上|上午|中午|下午|傍晚|晚上|深夜|凌晨)|\d+点|\d+:\d\d")


def is_time_tag(text):
    """Clock-time tags (晚上8点多, 6点半 · …) vs place tags (外滩·中央)."""
    return bool(_TIME_TAG.search(text))


EMOJI_FONT = "/System/Library/Fonts/Apple Color Emoji.ttc"


def _pin_img(ch, size):
    """A colour emoji (📍/⏰) in Apple Color Emoji (renders only at 160 px), scaled to sit like a CJK glyph of `size`."""
    ef = ImageFont.truetype(EMOJI_FONT, 160)
    im = Image.new("RGBA", (240, 240), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((40, 40), ch, font=ef, embedded_color=True)
    im = im.crop(im.getbbox())
    k = 1.0 * size / im.height
    return im.resize((max(1, int(im.width * k)), max(1, int(im.height * k))), Image.LANCZOS)


NOTE_STYLES = ("yellow", "paper", "glass", "title")
DEFAULT_NOTE_STYLE = "title"   # what new EDLs set (creator pick 2026-11-10); no "note_style" still means "yellow"


def subtitle(text, w, h, cache_dir, kind="speech", pos="bottom", style="yellow"):
    """kind='speech' (what people say, white), 'narration' (AI voiceover, light blue, speech size) or
    'note' (editor's explanatory caption for a
    silent shot — soft yellow, slightly smaller, so viewers can tell it isn't dialogue).
    style (EDL "note_style") for notes: 'title' = 片头字, warm-white Songti with soft shadows and no plate,
    the default from 2026-11-10 (the renderer blurs the video under its feathered scrim, see title_note_box);
    'glass' = frosted pane, ep 124's first cut (the renderer
    blurs the video behind it, see glass_box); 'paper' = cream chip + red bar (ep 110–123, kept so old
    projects rebuild unchanged); 'yellow' = plain soft-yellow caption (the original look)."""
    if kind == "note" and style == "title":
        return _cached(cache_dir, f"sub|note-title{TITLE_VERSION}|{text}|{_dims(w, h)}" + ("|top" if pos == "top" else ""),
                       lambda: _note_title(text, w, h, pos))
    if kind == "note" and style == "glass":
        return _cached(cache_dir, f"sub|note-glass{GLASS_VERSION}|{text}|{_dims(w, h)}" + ("|top" if pos == "top" else ""),
                       lambda: _note_glass(text, w, h, pos))
    if kind == "note" and style == "paper":
        return _cached(cache_dir, f"sub|note-paper|{text}|{_dims(w, h)}" + ("|top" if pos == "top" else ""),
                       lambda: _note_paper(text, w, h, pos))

    def render():
        im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        size, lines, f, cx, y = _caption_layout(d, text, w, h, kind, pos)
        lh = int(size * 1.3)
        for ln in lines:
            d.text((cx, y), ln, font=f, fill={"note": NOTE_COLOR, "narration": NARRATION_COLOR}.get(kind, "white"), anchor="ma",
                   stroke_width=max(2, size // 8), stroke_fill=(0, 0, 0, 230))
            y += lh
        return im
    return _cached(cache_dir, f"sub|{kind}|{text}|{_dims(w, h)}" + ("|top" if pos == "top" else ""), render)


DIARY_VERSION = 2        # bump when the diary text's look changes (part of the segment cache key)
DIARY_FONTS = [x for x in (_sys_face(_A8 + "PingFang.ttc", 3),                         # PingFang SC Regular
                           _sys_face("/System/Library/Fonts/PingFang.ttc", 3),
                           _sys_face("/System/Library/Fonts/Hiragino Sans GB.ttc", 0))  # W3
               if x] + [(p, 0) for p in SUB_FONTS]
_EMOJI = re.compile("([\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF]\ufe0f?)")


def diary(text, w, h, cache_dir, x=0.07, y=0.12):
    """Diary text (EDL `diary`): first-person lines, left-aligned, thin white, top-left corner at (x, y) of the
    frame. Line breaks are the author's (`\\n`); one emoji may sit in a line. A soft shadow, no plate. The text must
    sit in an empty part of the picture, never on a face: raises if it would leave the frame."""
    def render():
        size = int((w if _portrait(w, h) else h) * 0.050)
        body = _EMOJI.sub("", text)
        f = _face(DIARY_FONTS, size, body)
        ink = Image.new("L", (w, h), 0)
        d = ImageDraw.Draw(ink)
        pics = []
        X, Y, lh = int(w * x), int(h * y), int(size * 1.62)
        for ln in text.split("\n"):
            cx = X
            for part in _EMOJI.split(ln):
                if not part:
                    continue
                if _EMOJI.fullmatch(part):
                    im = _pin_img(part.replace("\ufe0f", ""), int(size * 1.02))
                    pics.append((im, (int(cx + size * 0.12), int(Y + size * 0.16))))
                    cx += im.width + size * 0.24
                else:
                    d.text((cx, Y), part, font=f, fill=255, anchor="la")
                    cx += d.textlength(part, font=f)
            if cx > w * 0.97 or Y + lh > h * 0.97:
                raise ValueError(f"diary text leaves the frame: {ln!r}")
            Y += lh
        u = h / 1080
        out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        for r, a, dy in ((22 * u, 1.7, 0), (7 * u, 1.5, 2 * u), (1.6 * u, 0.9, 1.2 * u)):
            sh = Image.new("L", (w, h), 0)
            sh.paste(ink, (0, int(round(dy))))
            sh = sh.filter(ImageFilter.GaussianBlur(r)).point(lambda p, a=a: min(175, int(p * a)))
            L = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            L.putalpha(sh)
            out = Image.alpha_composite(out, L)
        body_l = Image.new("RGBA", (w, h), (255, 255, 255, 0))
        body_l.putalpha(ink)
        out = Image.alpha_composite(out, body_l)
        for im, at in pics:
            out.alpha_composite(im, at)
        return out
    return _cached(cache_dir, f"diary{DIARY_VERSION}|{text}|{_dims(w, h)}|{x}|{y}", render)


def _caption_layout(d, text, w, h, kind, pos):
    """-> (size, lines, font, centre x, first-line y) of a plain (white speech / yellow note) caption."""
    if _portrait(w, h):
        size = int(w * (0.056 if kind == "note" else 0.062))
        f = _font(SUB_FONTS, size, text)
        lines = _wrap_balanced(d, text, f, w * (V_RIGHT - V_LEFT))
        cx = w * (V_LEFT + V_RIGHT) / 2   # centred in the safe span, clear of the buttons
        bottom = int(h * V_CAPTION_BOTTOM)
        top = int(h * 0.16)
    else:
        size = int(h * (0.046 if kind == "note" else 0.052))
        f = _font(SUB_FONTS, size, text)
        lines = _wrap(d, text, f, w * 0.84)
        cx = w / 2
        bottom = h - int(h * 0.07)
        top = int(h * 0.06)
    # pos="top": a note shown at the top while someone is talking (the bottom holds their words)
    y = top if pos == "top" else bottom - int(size * 1.3) * len(lines)
    return size, lines, f, cx, y


def subtitle_top(text, w, h, kind="speech", style="yellow"):
    """Top y (px) of a bottom caption's first line, as `subtitle` lays it out (same font, wrap and spacing)."""
    d = ImageDraw.Draw(Image.new("RGBA", (8, 8)))
    if kind == "note" and style == "paper":
        bottom = int(h * V_CAPTION_BOTTOM) if _portrait(w, h) else h - int(h * 0.07)
        return bottom - _note_paper_layout(d, text, w, h)[8]
    if kind == "note" and style == "glass":
        return glass_box(text, w, h, "bottom")[1]
    if kind == "note" and style == "title":
        return _note_title_layers(text, w, h, "bottom")[2]
    return _caption_layout(d, text, w, h, kind, "bottom")[4]


def _title_card_v(text, sub, kicker, w, h, limit=None):
    """9:16 title: an optional letter-spaced Latin kicker, the big title, a short yellow rule and the sub
    line, left-aligned on the safe margin; the block ends at 78 % of H (over the water, below the sky where
    white text vanishes into cloud), or above `limit`."""
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    probe = ImageDraw.Draw(im)
    x, right = int(w * 0.07), w * (V_RIGHT - 0.01)   # the title sits beside the button column too
    big, small, ks = int(w * 0.165), int(w * 0.052), int(w * 0.033)
    fb = _font(TITLE_FONTS, big, text)
    while big > w * 0.08 and probe.textbbox((x, 0), text, font=fb)[2] > right:
        big = int(big * 0.95)
        fb = _font(TITLE_FONTS, big, text)
    fs = _font(SUB_FONTS, small, sub or "")
    while sub and small > w * 0.03 and x + _len_dotted(probe, sub, fs) > right:
        small = int(small * 0.95)
        fs = _font(SUB_FONTS, small, sub)
    fk = _font(SUB_FONTS, ks, kicker or "")
    track = ks * 0.28                                   # letter spacing for the kicker

    def kick_w():
        return sum(probe.textlength(c, font=fk) for c in kicker) + track * (len(kicker) - 1)
    while kicker and ks > w * 0.02 and kick_w() > right - x:
        ks = int(ks * 0.95)
        fk = _font(SUB_FONTS, ks, kicker)
        track = ks * 0.28
    gap, bar_h = int(w * 0.03), max(4, w // 160)
    # heights from the real ink boxes (heavy CJK faces sit well inside their nominal size)
    bb = probe.textbbox((0, 0), text, font=fb)
    kb = probe.textbbox((0, 0), kicker, font=fk) if kicker else (0, 0, 0, 0)
    sb = probe.textbbox((0, 0), sub, font=fs) if sub else (0, 0, 0, 0)
    block = (kb[3] - kb[1] + gap if kicker else 0) + (bb[3] - bb[1]) + (gap + bar_h + gap + sb[3] - sb[1] if sub else 0)
    end = int(h * 0.78)
    if limit is not None:
        end = min(end, int(limit))
    top = max(int(h * 0.12), end - block)
    lay = []                                            # (kind, x, y_draw, text, font)
    y = top
    if kicker:
        lay.append(("k", x, y - kb[1], kicker, fk))
        y += kb[3] - kb[1] + gap
    lay.append(("t", x, y - bb[1], text, fb))
    y += bb[3] - bb[1]
    bar_y = None
    if sub:
        bar_y = y + gap
        y = bar_y + bar_h + gap
        lay.append(("s", x, y - sb[1], sub, fs))
    shadow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    off = max(3, w // 300)

    def draw_kicker(dr, x0, y0, fill):
        cx = x0
        for c in kicker:
            dr.text((cx, y0), c, font=fk, fill=fill)
            cx += probe.textlength(c, font=fk) + track
    for kind, lx, ly, t, f in lay:
        if kind == "k":
            draw_kicker(sd, lx + off, ly + off, (0, 0, 0, 190))
        elif kind == "s":
            _text_dotted(sd, (lx + off, ly + off), t, f, (0, 0, 0, 180))
        else:
            sd.text((lx + off, ly + off), t, font=f, fill=(0, 0, 0, 180))
    im = Image.alpha_composite(im, shadow.filter(ImageFilter.GaussianBlur(w * 0.008)))
    d = ImageDraw.Draw(im)
    for kind, lx, ly, t, f in lay:
        if kind == "k":
            draw_kicker(d, lx, ly, (255, 214, 90, 255))
        elif kind == "t":
            d.text((lx, ly), t, font=f, fill="white")
        else:
            _text_dotted(d, (lx, ly), t, f, "white", stroke_width=max(2, small // 18), stroke_fill=(0, 0, 0, 200))
    if bar_y is not None:
        d.rectangle([x, bar_y, x + int(w * 0.09), bar_y + bar_h], fill=(255, 214, 90, 255))
    return im


def title_card(text, sub, w, h, cache_dir, limit=None, kicker=""):
    """Big lower-left title with a soft shadow, e.g. 'Day 1' / '圣约翰岛 St. John'.
    `limit` (px): the title block's ink must end above it, e.g. the top of a two-line caption shown at the
    same time; the block moves up when needed (creator, ep 100 review: title sub-line ran into the caption).
    `kicker`: a small letter-spaced line above the title (9:16 canvas only so far)."""
    if _portrait(w, h):
        return _cached(cache_dir, f"title-v|{text}|{sub}|{kicker}|{_dims(w, h)}" + (f"|lim{int(limit)}" if limit is not None else ""),
                       lambda: _title_card_v(text, sub, kicker, w, h, limit))

    def render():
        im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        big, small = int(h * 0.12), int(h * 0.045)
        x, y = int(w * 0.07), int(h * 0.58)
        # Shrink to fit: long EN+ZH titles ran off the right edge (ep 100 QA). Keep ink inside 93 % of the width.
        probe = ImageDraw.Draw(im)
        fb = _font(TITLE_FONTS, big, text)
        while big > h * 0.05 and probe.textbbox((x, y), text, font=fb)[2] > w * 0.93:
            big = int(big * 0.94)
            fb = _font(TITLE_FONTS, big, text)
        fs = _font(SUB_FONTS, small, sub or "")
        while sub and small > h * 0.025 and probe.textbbox((x, y), sub, font=fs)[2] > w * 0.93:
            small = int(small * 0.94)
            fs = _font(SUB_FONTS, small, sub or "")
        # Lay out from the glyphs' real ink box — heavy CJK faces run well below the nominal size.
        gap, bar_h = int(h * 0.022), max(3, h // 300)

        def layout(y):
            bottom = probe.textbbox((x, y), text, font=fb)[3]
            bar_y = bottom + gap
            sub_y = bar_y + bar_h + gap
            end = probe.textbbox((x, sub_y), sub, font=fs)[3] if sub else bar_y + bar_h
            return bar_y, sub_y, end
        bar_y, sub_y, end = layout(y)
        if limit is not None and end > limit:  # lift the whole block clear of the caption below it
            y = max(int(h * 0.12), y - (end - int(limit)))
            bar_y, sub_y, end = layout(y)
        shadow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        sd = ImageDraw.Draw(shadow)
        sd.text((x + 4, y + 4), text, font=fb, fill=(0, 0, 0, 170))
        if sub:
            sd.text((x + 3, sub_y + 3), sub, font=fs, fill=(0, 0, 0, 170))
        im = Image.alpha_composite(im, shadow.filter(ImageFilter.GaussianBlur(h * 0.006)))
        d = ImageDraw.Draw(im)
        d.text((x, y), text, font=fb, fill="white")
        if sub:
            d.rectangle([x, bar_y, x + int(w * 0.05), bar_y + bar_h], fill=(255, 214, 90, 255))
            # thin dark outline: the sub line was unreadable over bright rock / sand (ep 86 QA)
            d.text((x, sub_y), sub, font=fs, fill="white", stroke_width=max(2, small // 18),
                   stroke_fill=(0, 0, 0, 200))
        return im
    return _cached(cache_dir, f"title|{text}|{sub}|{w}x{h}" + (f"|lim{int(limit)}" if limit is not None else ""), render)


def place_tag(text, w, h, cache_dir, pos="tl", style=None):
    """Small translucent pill: a location label (top-left), or with pos="tr" top-right, e.g. a
    trip-series day marker on a card whose top-left already holds the card's own title.
    style="title" (EDL note_style "title"): no pill, a champagne rule + warm-white Songti, matching the notes."""
    if style == "title":
        return _cached(cache_dir, f"tag-title{TITLE_VERSION}|{text}|{_dims(w, h)}|{pos}" + ("|clock" if is_time_tag(text) else ""),
                       lambda: _place_tag_title(text, w, h, pos))
    def render():
        im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        v = _portrait(w, h)
        size = int(w * 0.046) if v else int(h * 0.042)
        f = _font(SUB_FONTS, size, text)
        pad = size * 0.6
        tw = _len_dotted(d, text, f) if v else d.textlength(text, font=f)
        x, y = (int(w * V_LEFT), int(h * V_TOP)) if v else (int(w * 0.04), int(h * 0.05))
        if pos == "tr":
            x = int(w * (0.94 if v else 0.96) - (tw + pad * 2 + size * 0.7))
        d.rounded_rectangle([x, y, x + tw + pad * 2 + size * 0.7, y + size + pad * 1.4],
                            radius=int(size * 0.5), fill=(0, 0, 0, 120))
        d.ellipse([x + pad, y + pad * 0.7 + size * 0.3, x + pad + size * 0.4, y + pad * 0.7 + size * 0.7],
                  fill=(255, 214, 90, 255))
        # centre the glyphs' real ink on the pill's midline (nominal top sat low, 117 review)
        bb = d.textbbox((0, 0), text, font=f)
        cy = y + (size + pad * 1.4) / 2
        if v:
            _text_dotted(d, (x + pad + size * 0.7, cy - (bb[1] + bb[3]) / 2), text, f, "white")
        else:
            d.text((x + pad + size * 0.7, cy - (bb[1] + bb[3]) / 2), text, font=f, fill="white")
        return im
    return _cached(cache_dir, f"tag2|{text}|{_dims(w, h)}" + (f"|{pos}" if pos != "tl" else ""), render)


def _hex(c):
    c = c.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def card(text, sub, w, h, cache_dir, bg="#ffd84d", fg="#1f2937"):
    """Full-frame playful time card ("两小时后……"): sunburst background, tilted heavy text with a
    thick white outline. Original design — no borrowed show branding."""
    def render():
        import math
        base = _hex(bg)
        light = tuple(min(255, int(v + (255 - v) * 0.35)) for v in base)
        im = Image.new("RGBA", (w, h), base + (255,))
        d = ImageDraw.Draw(im)
        cx, cy, r, n = w / 2, h / 2, math.hypot(w, h), 18
        for k in range(0, n * 2, 2):
            a0, a1 = 2 * math.pi * k / (n * 2), 2 * math.pi * (k + 1) / (n * 2)
            d.polygon([(cx, cy), (cx + r * math.cos(a0), cy + r * math.sin(a0)),
                       (cx + r * math.cos(a1), cy + r * math.sin(a1))], fill=light + (255,))
        # soft vignette so the text pops
        vg = Image.new("L", (w, h), 0)
        ImageDraw.Draw(vg).ellipse([-w * 0.2, -h * 0.35, w * 1.2, h * 1.35], fill=255)
        vg = vg.filter(ImageFilter.GaussianBlur(h * 0.12))
        dark = Image.new("RGBA", (w, h), (0, 0, 0, 90))
        im = Image.composite(im, Image.alpha_composite(im, dark), vg)

        size = int(h * 0.15)
        f = _font(TITLE_FONTS, size, text)
        layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ld = ImageDraw.Draw(layer)
        ld.text((w / 2, h / 2 - (size * 0.35 if sub else 0)), text, font=f, fill=_hex(fg) + (255,),
                anchor="mm", stroke_width=max(4, size // 9), stroke_fill=(255, 255, 255, 255))
        if sub:
            fs = _font(SUB_FONTS, int(h * 0.05), sub)
            ld.text((w / 2, h / 2 + size * 0.75), sub, font=fs, fill=_hex(fg) + (255,), anchor="mm",
                    stroke_width=max(2, h // 250), stroke_fill=(255, 255, 255, 255))
        layer = layer.rotate(-4, resample=Image.BICUBIC, center=(w / 2, h / 2))
        shadow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        shadow.paste((0, 0, 0, 110), (int(h * 0.008), int(h * 0.012)), layer.split()[3])
        im = Image.alpha_composite(im, shadow.filter(ImageFilter.GaussianBlur(h * 0.006)))
        return Image.alpha_composite(im, layer).convert("RGB")
    return _cached(cache_dir, f"card|{text}|{sub}|{bg}|{fg}|{w}x{h}", render)


def arrow(label, x, y, w, h, cache_dir):
    """A bold labelled arrow whose tip points at (x, y) (0-1 of the frame) — for animals too
    small to see. Tail sits above the target (below it if the target is near the top edge)."""
    def render():
        import math
        im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        tx, ty = x * w, y * h
        L = h * 0.16
        up = ty > h * 0.3
        ang = math.radians(-60 if up else 60)          # tail up-left (or down-left)
        sx, sy = tx - L * math.cos(ang) * 0.6, ty + L * math.sin(ang)
        gap = h * 0.012                                  # don't cover the animal itself
        ex, ey = tx - gap * math.cos(ang) * 0.6, ty + gap * math.sin(ang)
        lw, head = max(4, h // 110), h * 0.035
        # shaft + head, drawn twice: dark outline then yellow
        a = math.atan2(ey - sy, ex - sx)
        pts = [(ex, ey), (ex - head * math.cos(a - 0.45), ey - head * math.sin(a - 0.45)),
               (ex - head * math.cos(a + 0.45), ey - head * math.sin(a + 0.45))]
        for col, extra in (((0, 0, 0, 200), lw * 0.9), ((255, 214, 90, 255), 0)):
            d.line([(sx, sy), (ex - head * 0.6 * math.cos(a), ey - head * 0.6 * math.sin(a))],
                   fill=col, width=int(lw + extra))
            d.polygon(pts, fill=col, outline=col if extra else None)
            if extra:
                d.line(pts + [pts[0]], fill=col, width=int(extra))
        if label:
            size = int(h * 0.04)
            f = _font(SUB_FONTS, size, label)
            tw = d.textlength(label, font=f)
            bx = min(max(sx - tw / 2 - size * 0.4, 8), w - tw - size - 8)
            by = sy - size * 1.6 if up else sy + size * 0.2
            d.rounded_rectangle([bx, by, bx + tw + size * 0.8, by + size * 1.4], radius=int(size * 0.4),
                                fill=(0, 0, 0, 150))
            d.text((bx + size * 0.4, by + size * 0.15), label, font=f, fill=(255, 214, 90, 255))
        return im
    return _cached(cache_dir, f"arrow|{label}|{x:.3f}|{y:.3f}|{w}x{h}", render)


def spotlight(label, x, y, r, w, h, cache_dir, dim=0.55):
    """Dim the whole frame except a soft-edged circle of radius r (fraction of the frame height)
    centred on (x, y) (0-1 of the frame), with a thin ring and an optional label beside it —
    for an animal hiding behind a fence or in shade that an arrow alone doesn't reveal."""
    def render():
        cx, cy, rr = x * w, y * h, r * h
        mask = Image.new("L", (w, h), int(255 * dim))
        ImageDraw.Draw(mask).ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=0)
        mask = mask.filter(ImageFilter.GaussianBlur(rr * 0.12))
        im = Image.new("RGBA", (w, h), (0, 0, 0, 255))
        im.putalpha(mask)
        d = ImageDraw.Draw(im)
        lw = max(3, h // 270)
        d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], outline=(255, 214, 90, 230), width=lw)
        if label:
            size = int(h * 0.045)
            f = _font(SUB_FONTS, size, label)
            tw = d.textlength(label, font=f)
            right = cx + rr + size * 0.6 + tw + size < w
            bx = cx + rr + size * 0.5 if right else cx - rr - size * 0.5 - tw - size * 0.8
            bx = min(max(bx, 8), w - tw - size - 8)
            by = min(max(cy - size * 0.7, 8), h - size * 2)
            d.rounded_rectangle([bx, by, bx + tw + size * 0.8, by + size * 1.4], radius=int(size * 0.4),
                                fill=(0, 0, 0, 170))
            d.text((bx + size * 0.4, by + size * 0.15), label, font=f, fill=(255, 214, 90, 255))
        return im
    return _cached(cache_dir, f"spot|{label}|{x:.3f}|{y:.3f}|{r:.3f}|{dim}|{w}x{h}", render)


GAUGE_FPS = 10


def gauge_frames(g, dur, w, h, cache_dir):
    """Animated meter (depth / altitude) for one shot, as a PNG sequence at GAUGE_FPS.

    g = {"from": 0, "to": -80, "max": -230, "label": "深度", "unit": "米", "step": 50,
         "t0": 0, "t1": dur (shot-local s), "fade_in": false, "fade_out": false}
    The value eases from→to between t0 and t1; a vertical track (0 at the top, `max` at the
    bottom, ticks every `step`) fills up to a marker. Returns (pattern, x, y) for an
    image2 input overlaid at (x, y) — the images are only the panel's size, not the frame's.
    """
    import math
    v0, v1 = float(g.get("from", 0)), float(g.get("to", 0))
    vmax = float(g.get("max", v1 or 1)) or 1.0
    t0, t1 = float(g.get("t0", 0)), float(g.get("t1", dur))
    label, unit, step = g.get("label", ""), g.get("unit", ""), float(g.get("step", 50))
    pw, ph = int(w * 0.125), int(h * 0.60)
    x, y = w - int(w * 0.03) - pw, int(h * 0.17)
    n = max(1, int(math.ceil(dur * GAUGE_FPS)))
    key = hashlib.sha1(f"{VERSION}|gauge|{sorted(g.items())}|{dur:.3f}|{w}x{h}".encode()).hexdigest()[:16]
    d_out = os.path.join(cache_dir, f"gauge_{key}")
    pattern = os.path.join(d_out, "%04d.png")
    if os.path.exists(os.path.join(d_out, f"{n - 1:04d}.png")):
        return pattern, x, y
    os.makedirs(d_out, exist_ok=True)
    fl, fv, ft = _font(SUB_FONTS, int(h * 0.030)), _font(TITLE_FONTS, int(h * 0.050)), _font(SUB_FONTS, int(h * 0.020))
    ty0, ty1 = ph * 0.20, ph * 0.94                    # track top (value 0) / bottom (value max)
    tx = pw * 0.30
    yellow, white = (255, 214, 90, 255), (255, 255, 255, 235)

    def ypos(v):
        return ty0 + (ty1 - ty0) * max(0.0, min(1.0, v / vmax))

    for k in range(n):
        t = k / GAUGE_FPS
        u = max(0.0, min(1.0, (t - t0) / max(1e-6, t1 - t0)))
        v = v0 + (v1 - v0) * (0.5 - 0.5 * math.cos(math.pi * u))
        im = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle([0, 0, pw - 1, ph - 1], radius=int(pw * 0.12), fill=(0, 0, 0, 125))
        if label:
            d.text((pw / 2, ph * 0.035), label, font=fl, fill=white, anchor="mt")
        val = f"{round(v):d}".replace("-", "−") + (f" {unit}" if unit else "")
        d.text((pw / 2, ph * 0.09), val, font=fv, fill=yellow, anchor="mt",
               stroke_width=max(2, h // 400), stroke_fill=(0, 0, 0, 220))
        lw = max(4, int(w * 0.004))
        d.line([(tx, ty0), (tx, ty1)], fill=(255, 255, 255, 110), width=lw)
        m = 0.0
        while abs(m) <= abs(vmax) + 1e-6:              # ticks every `step`, labelled
            yy = ypos(m)
            d.line([(tx - lw * 2, yy), (tx + lw * 2, yy)], fill=(255, 255, 255, 170), width=max(2, lw // 2))
            d.text((tx + lw * 3.5, yy), f"{int(m)}".replace("-", "−"), font=ft, fill=(255, 255, 255, 190), anchor="lm")
            m += step if vmax > 0 else -step
        ym = ypos(v)
        d.line([(tx, ty0), (tx, ym)], fill=yellow, width=lw)
        r = lw * 2.4
        d.ellipse([tx - r, ym - r, tx + r, ym + r], fill=yellow, outline=(0, 0, 0, 220), width=max(2, lw // 2))
        a = 1.0
        if g.get("fade_in"):
            a = min(a, t / 0.3)
        if g.get("fade_out"):
            a = min(a, (dur - t) / 0.3)
        if a < 1.0:
            im.putalpha(im.getchannel("A").point(lambda p: int(p * max(0.0, a))))
        im.save(os.path.join(d_out, f"{k:04d}.png"), compress_level=1)
    return pattern, x, y
