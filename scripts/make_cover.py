#!/usr/bin/env python3
"""Make covers in the default style (one full photo + white slanted text) and register them for 审片.app.

One cover:
  ./venv/bin/python scripts/make_cover.py --photo a.jpg --out "<project>/02 - Export/thumbnail/v2" --id 9_stairs \\
      --big '爬了/800级台阶' --small '从山脚走到山顶' --place '某地 SOMEWHERE' --at bottom-left --size 260

A whole round (a trip shares `defaults`, so its covers share one look):
  ./venv/bin/python scripts/make_cover.py --config covers.json --out ".../thumbnail/v2" [--only 9_stairs,10_noodles]
  {"defaults": {"place": "某地 SOMEWHERE"},
   "covers": [{"id": "9_stairs", "title": "9 · 爬了800级台阶", "tag": "推荐", "why": "…", "photo": "~/a.jpg",
               "big": "爬了/800级台阶", "small": "从山脚走到山顶", "at": "bottom-left", "size": 260}]}

Options per cover (points are on a 1920×1080 cover; 16:10 is cut again from the photo, never padded):
  big     big text, / starts a new line. Leave it out for the choosing round: photo only
  small, place          one small line under the big text; place name above it
  at      top-left | top-right | bottom-left | bottom-right; pos [x, y] puts that corner of the text at a point
  size, small_size, place_size     240, 64, 64
  crop    [centre x, top y, width] as fractions of the photo; side: 0 keeps the left, 1 the right, when 16:10 is narrower
  retouch false = off; gamma 1.08 = brighter; tone [brightness, contrast, colour]; dark .5 = shade behind the text
  face_ok a reason, after looking at full size, to accept a failed face check (e.g. a face printed on a cup)

Per cover: <id>_youtube.jpg 1920×1080 (≤ 1.9 MB), <id>_bilibili.jpg 1920×1200, <id>_360.jpg, <id>_168.jpg. Then faces
are checked on both shapes (cut by the frame? under the text?). A cover that fails is not listed in covers.json and the
exit code is 1. covers.json is written last and in one go. --keep-from <older v folder> also carries over its other
candidates, because the app only shows the newest folder. A contact sheet at 168 px goes to /tmp/covers_168.png.
"""
import argparse
import glob
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, ".."), HERE]
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402
from face_check import detect  # noqa: E402
from src.thumbnail_generator.slant import render  # noqa: E402

SHAPES = (("youtube", 1080, 1_900_000), ("bilibili", 1200, 4_800_000))
FILES = ("youtube", "bilibili", "360", "168")


def save(im, path, limit=None):
    for q in (93, 90, 86, 82, 76, 70):
        im.save(path, quality=q, subsampling=0 if q > 86 else 2, optimize=True)
        if not limit or os.path.getsize(path) <= limit:
            return


def under_text(mask, faces):
    """Faces (with hair or hat above them) that the text touches."""
    H, W = mask.shape
    bad = 0
    for x0, y0, x1, y1 in faces:
        top = max(0, y0 - .6 * (y1 - y0))
        bad += bool((mask[int(top * H):int(y1 * H), int(max(0, x0) * W):int(x1 * W)] > 40).any())
    return bad


def make(c, out, tmp):
    """Write the four files; return the problems found."""
    src = sorted(glob.glob(os.path.expanduser(c["photo"]))) or [os.path.expanduser(c["photo"])]
    photo, bgs, masks = Image.open(src[0]), [], []
    for name, H, limit in SHAPES:
        cover, mask, bg = render(photo, c, 1920, H)
        save(cover, f"{out}/{c['id']}_{name}.jpg", limit)
        if H == 1080:
            for w in (360, 168):
                save(cover.resize((w, round(w * 9 / 16)), Image.LANCZOS), f"{out}/{c['id']}_{w}.jpg")
        bgs.append(f"{tmp}/{c['id']}_{name}.jpg")
        bg.save(bgs[-1], quality=92)
        masks.append(np.asarray(mask))
    if sys.platform != "darwin":
        return ["脸部检查只能在 macOS 上跑，请自己看原尺寸"]
    found, bad = detect(bgs), []
    for p, m, (name, _, _) in zip(bgs, masks, SHAPES):
        if p not in found:
            bad.append(f"{name}：没读到脸部结果")
        elif under_text(m, found[p].get("faces", [])):
            bad.append(f"{name}：字压到脸或帽子")
    r = subprocess.run([sys.executable, HERE + "/face_check.py", *bgs], capture_output=True, text=True, check=False)
    if r.returncode:
        bad.append("脸离画面边太近：\n" + r.stdout.strip())
    return bad


def register(out, entries, keep_from):
    path, old = f"{out}/covers.json", []
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            old = json.load(f)["covers"]
    ids = {e["id"] for e in entries}
    if keep_from:
        with open(os.path.join(keep_from, "covers.json"), encoding="utf-8") as f:
            for c in json.load(f)["covers"]:
                if c["id"] not in ids | {o["id"] for o in old}:
                    for n in FILES:
                        shutil.copy2(os.path.join(keep_from, f"{c['id']}_{n}.jpg"), out)
                    old.append(c)
    new = {e["id"]: e for e in entries}
    merged = [new.pop(o["id"], o) for o in old] if not keep_from else [o for o in old if o["id"] not in ids]
    merged = list(new.values()) + merged
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        json.dump({"covers": merged}, f, ensure_ascii=False, indent=1)
    os.replace(path + ".tmp", path)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--out", required=True)
    for k in ("config", "only", "keep-from", "photo", "id", "title", "tag", "why", "big", "small", "place", "at", "face_ok"):
        p.add_argument("--" + k)
    p.add_argument("--size", type=float)
    p.add_argument("--pos", type=lambda s: [float(v) for v in s.split(",")])
    p.add_argument("--crop", type=lambda s: [float(v) for v in s.split(",")])
    a = p.parse_args()
    if a.config:
        with open(a.config, encoding="utf-8") as f:
            j = json.load(f)
        covers = [{**j.get("defaults", {}), **c} for c in j["covers"] if not a.only or c["id"] in a.only.split(",")]
    elif a.photo and a.id:
        covers = [{k: v for k, v in vars(a).items() if v is not None and k not in ("config", "only", "keep_from", "out")}]
    else:
        p.error("give --config, or --photo and --id")
    os.makedirs(a.out, exist_ok=True)
    good, failed = [], 0
    with tempfile.TemporaryDirectory() as tmp:
        for c in covers:
            bad = make(c, a.out, tmp)
            ok = not bad or c.get("face_ok")
            print("✓" if not bad else "△ 已说明原因" if ok else "✗ 没登记", c["id"], *bad)
            failed += not ok
            if ok:
                text = c.get("big", "").replace("/", "")
                title = c.get("title") or " · ".join(t for t in (c["id"].split("_")[0], text) if t)
                good.append({"id": c["id"], "title": title, "tag": c.get("tag", ""), "why": c.get("why", "")})
    if good:
        register(a.out, good, a.keep_from)
    sheet = Image.new("RGB", (6 * 176, -(-len(covers) // 6) * 102), "white")
    for i, c in enumerate(covers):
        sheet.paste(Image.open(f"{a.out}/{c['id']}_168.jpg"), (i % 6 * 176, i // 6 * 102))
    sheet.save("/tmp/covers_168.png")
    print("手机大小一起看：/tmp/covers_168.png")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
