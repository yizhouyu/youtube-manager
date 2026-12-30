"""Default cover lettering: one full-bleed photo + white slanted text that grows from left to right.

    from src.thumbnail_generator.slant import render
    cover, mask, photo = render(Image.open("photo.jpg"), {"big": "爬了/800级台阶", "place": "某地 SOMEWHERE"}, 1920, 1080)

Only the photo's crop, retouch and overall tone change; nothing in it is moved, removed or added. The text is one
block: place (small, along the top edge), big lines, optional small line underneath. White, no stroke; the photo behind
the letters is softly darkened instead. Font: Smiley Sans 得意黑 (assets/fonts, SIL OFL 1.1). A character the font does
not have raises an error, so no other font is ever mixed in. Options are listed in scripts/make_cover.py.
"""
import math
import os

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps

from .retouch import retouch

FONT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "assets", "fonts", "SmileySans-Oblique.otf")
SS = 1.5            # draw larger, then shrink: cleaner edges
MARGIN = 44         # px at 1920 wide; text never gets closer to the frame edge
PERSP = .56         # height of the left edge compared with the right edge
RISE = 5            # degrees the whole block climbs
STEP = .30          # each big line starts this much (of the font size) further right
_fonts = {}


def _font(px):
    px = max(8, round(px))
    if px not in _fonts:
        _fonts[px] = ImageFont.truetype(FONT, px)
    return _fonts[px]


def missing(text):
    """Characters the font cannot draw."""
    f = _font(60)
    empty = (f.getmask("\uffff").size, bytes(f.getmask("\uffff")))
    return [c for c in dict.fromkeys(text) if not c.isspace() and (f.getmask(c).size, bytes(f.getmask(c))) == empty]


def crop(im, c, W, H):
    """Cut W×H out of the photo. c["crop"] = [centre x, top y, width], fractions of the photo, written for 16:9.
    A taller frame (16:10) grows up and down first; when the photo is not tall enough it gets narrower, keeping the
    side c["side"] (0 left … 1 right). Returns the picture and a map from 1920×1080 cover points to this one."""
    iw, ih = im.size
    cx, y0, w = c.get("crop", (.5, 0, 1))

    def box(W, H):
        cw, ch = w * iw, w * iw * H / W
        x = min(max(cx * iw - cw / 2, 0), iw - cw)
        if ch > ih:
            n = ih * W / H
            x, cw, ch = x + (cw - n) * c.get("side", .5), n, ih
        y = min(max(y0 * ih - (ch - cw * 9 / 16) / 2, 0), ih - ch)
        return x, y, cw, ch
    x, y, cw, ch = box(W, H)
    X, Y, CW, _ = box(1920, 1080)
    out = im.resize((W, H), Image.LANCZOS, box=(x, y, x + cw, y + ch))
    return out, (lambda px, py: ((X + px * CW / 1920 - x) * W / cw, (Y + py * CW / 1920 - y) * W / cw)), W / cw


def _line(text, px, gap=.06, fat=.016):
    f = _font(px)
    sw, p = round(px * fat), 8
    m = Image.new("L", (int(sum(f.getlength(ch) + px * gap for ch in text)) + 2 * p + 40, int(px * 1.5)))
    d, x = ImageDraw.Draw(m), p + 4
    for ch in text:
        d.text((x, px * 1.1), ch, font=f, fill=255, stroke_width=sw, anchor="ls")
        x += f.getlength(ch) + px * gap
    return m.crop(m.getbbox())


def _big(lines, z, align):
    """Stacked big lines, then the left side squeezed so the text seems to rush forward."""
    rows = [_line(t, z, gap=.03, fat=.010) for t in lines]
    lead, off = z * 1.04, [i * STEP * z for i in range(len(rows))]
    ref = _font(z).getbbox("国", anchor="ls")
    wide = max(r.width + o for r, o in zip(rows, off))
    m = Image.new("L", (int(wide) + 4, int(lead * len(rows) + z * .3)))
    for i, (t, r) in enumerate(zip(lines, rows)):
        top = min(_font(z).getbbox(ch, anchor="ls")[1] for ch in t)
        x = off[i] if align == "l" else wide - r.width - off[len(rows) - 1 - i]
        L = Image.new("L", m.size)
        L.paste(r, (int(x), int(i * lead + z * .1 + top - ref[1])))
        m = ImageChops.lighter(m, L)
    m = m.crop(m.getbbox())
    w, h = m.size
    d = h * (1 - PERSP) / 2
    src = [(0, 0), (w, 0), (w, h), (0, h)]
    dst = [(w * .03, d * 1.5), (w, 0), (w, h), (w * .03, h - d * .5)]
    A, B = [], []
    for (X, Y), (x, y) in zip(src, dst):
        A += [[x, y, 1, 0, 0, 0, -X * x, -X * y], [0, 0, 0, x, y, 1, -Y * x, -Y * y]]
        B += [X, Y]
    m = m.transform(m.size, Image.PERSPECTIVE, np.linalg.solve(np.array(A, float), np.array(B, float)), Image.BICUBIC)
    slope = math.degrees(math.atan2(d * 1.5, w)) * .9 + RISE
    m = m.rotate(RISE, Image.BICUBIC, expand=True)
    return m.crop(m.getbbox()), min(slope, 14)


def _attach(block, line, above, gap):
    """Slide a small line towards the block until `gap` px are left, so it always hugs the letters."""
    x0 = np.flatnonzero(np.asarray(block).max(0) > 99)[0]
    w = max(block.width, x0 + line.width)
    a, b = np.zeros((block.height, w), bool), np.zeros((line.height, w), bool)
    a[:, :block.width] = np.asarray(block) > 60
    b[:, x0:x0 + line.width] = np.asarray(line) > 60
    # widen both sideways a little so diagonal neighbours keep their distance too
    reach, run = int(gap / 2), np.cumsum(np.pad(a, ((0, 0), (1, 0))).astype("int32"), 1)
    lo, hi = np.clip(np.arange(w) - reach, 0, w), np.clip(np.arange(w) + reach + 1, 0, w)
    a = run[:, hi] > run[:, lo]
    cols = np.flatnonzero(a.any(0) & b.any(0))
    ah, bh = block.height, line.height
    if above:      # y offset of the line relative to the block
        dy = min(int(a[:, c].argmax()) - (bh - int(b[::-1, c].argmax())) for c in cols) - gap
    else:
        dy = max((ah - int(a[::-1, c].argmax())) - int(b[:, c].argmax()) for c in cols) + gap
    dy = int(round(dy))
    top = min(0, dy)
    out = Image.new("L", (w, max(ah, dy + bh) - top))
    out.paste(block, (0, -top))
    L = Image.new("L", out.size)
    L.paste(line, (int(x0), dy - top))
    return ImageChops.lighter(out, L)


def text_block(c, align="l"):
    """The whole text as one mask, drawn at SS times the 1920-wide size."""
    bad = missing(c.get("big", "") + c.get("small", "") + c.get("place", ""))
    if bad:
        raise ValueError(f"得意黑缺这些字：{''.join(bad)}，换一个说法")
    m, slope = _big([t for t in c["big"].split("/") if t], c.get("size", 240) * SS, align)
    for key, above, px in (("place", True, c.get("place_size", 64)), ("small", False, c.get("small_size", 64))):
        if c.get(key):
            t = _line(c[key], px * SS).rotate(slope if above else RISE, Image.BICUBIC, expand=True)
            m = _attach(m, t.crop(t.getbbox()), above, .34 * px * SS)
    return m.crop(m.getbbox())


def render(photo, c, W=1920, H=1080):
    """Returns (cover, text mask, photo without text). Without c["big"] it is just the photo, for the choosing round."""
    im, mp, zoom = crop(ImageOps.exif_transpose(photo).convert("RGB"), c, W, H)
    if zoom > 1.05:
        print(f"  照片放大了 {zoom:.2f} 倍，看清楚糊不糊")
    if c.get("retouch", True):
        im = retouch(im, "natural")
    if c.get("gamma"):
        im = Image.fromarray(((np.asarray(im) / 255.) ** (1 / c["gamma"]) * 255).astype("uint8"))
    for cls, k in zip((ImageEnhance.Brightness, ImageEnhance.Contrast, ImageEnhance.Color), c.get("tone", (1, 1, 1))):
        im = cls(im).enhance(k)
    A = Image.new("L", (W, H))
    if not c.get("big"):
        return im, A, im
    at = c.get("at", "top-left")
    right, bottom = at.endswith("right"), at.startswith("bottom")
    T = text_block(c, "r" if right else "l")
    tw, th = T.width / SS, T.height / SS
    k = min(1, (W - 2 * MARGIN) / tw, (H - 2 * MARGIN) / th)
    if k < 1:
        print(f"  字太大，缩到 {k:.2f}")
    T = T.resize((round(tw * k), round(th * k)), Image.LANCZOS)
    # pos is the block's own corner, in 1920×1080 cover points; it follows the photo into 16:10
    x, y = mp(*c["pos"]) if c.get("pos") else (W - 70 if right else 70, H - 60 if bottom else 60)
    x, y = x - T.width * right, y - T.height * bottom
    X, Y = min(max(x, MARGIN), W - MARGIN - T.width), min(max(y, MARGIN), H - MARGIN - T.height)
    if abs(X - x) + abs(Y - y) > 3:
        print(f"  {W}×{H}：字挪回安全边 {round(X - x)}, {round(Y - y)}")
    A.paste(T, (round(X), round(Y)))
    a, small = np.asarray(im).astype(np.float32), A.resize((W // 4, H // 4), Image.BILINEAR)
    for r, gain, s in ((26, 1.9, c.get("dark", .5)), (6, 1.2, .24)):      # soft shade behind the text, no outline
        g = np.asarray(small.filter(ImageFilter.GaussianBlur(r)).resize((W, H), Image.BICUBIC)).astype(np.float32) / 255
        a *= 1 - s * np.clip(g * gain, 0, 1)[..., None]
    out = Image.fromarray(a.clip(0, 255).astype("uint8"))
    out.paste((255, 255, 255), (0, 0), A)
    return out, A, im
