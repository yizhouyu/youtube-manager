"""make_cover: text stays inside the frame on both shapes, small lines never touch the big ones, a missing glyph stops
the run, text over a face is caught, four files + covers.json come out, older candidates are carried over."""
import json
import os
import subprocess
import sys
import tempfile
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402
from make_cover import FILES, under_text  # noqa: E402
from src.thumbnail_generator import slant  # noqa: E402

photo = Image.fromarray(np.random.default_rng(0).integers(60, 120, (900, 1600, 3), "uint8")).resize((2400, 1350))
base = {"small": "从山脚走到山顶", "place": "某地 SOMEWHERE", "retouch": False}
for at, big, size, H in (("top-left", "爬了/800级台阶", 260, 1080), ("top-right", "没有/招牌的/小店", 400, 1200),
                         ("bottom-left", "一句话写完整", 200, 1200), ("bottom-right", "没有/招牌的/小店", 400, 1080)):
    _, m, _ = slant.render(photo, {**base, "big": big, "size": size, "at": at}, 1920, H)
    ys, xs = np.where(np.asarray(m) > 40)
    assert xs.min() > 36 and ys.min() > 36 and xs.max() < 1884 and ys.max() < H - 36, (at, big, H)

parts = [slant.text_block({**base, "big": "爬了/800级台阶", **o}) for o in ({"small": "", "place": ""}, {"small": ""}, {})]
ink = [int((np.asarray(p) > 128).sum()) for p in parts]
assert ink[0] < ink[1] < ink[2]
alone = [int((np.asarray(slant._line(base[k], 64 * slant.SS)) > 128).sum()) for k in ("place", "small")]
for grown, own in zip((ink[1] - ink[0], ink[2] - ink[1]), alone):
    assert abs(grown - own) < .04 * own, "a small line overlaps the big text"

assert slant.missing("爬了800级台阶 JOSÉ") == [] and slant.missing("走\U0002070e") == ["\U0002070e"]
mask = np.zeros((1080, 1920), "uint8")
mask[300:400, 900:1000] = 255
assert under_text(mask, [(.45, .25, .55, .5)]) == 1 and under_text(mask, [(.45, .42, .55, .6)]) == 1   # face, hat
assert under_text(mask, [(.1, .25, .2, .5)]) == 0

with tempfile.TemporaryDirectory() as td:
    photo.save(td + "/p.jpg")
    run = lambda *a: subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "make_cover.py"),
                                     "--photo", td + "/p.jpg", *a], capture_output=True, text=True, check=False)
    r = run("--out", td + "/v1", "--id", "1_a")                                   # choosing round: photo only
    assert r.returncode == 0, r.stdout + r.stderr
    r = run("--out", td + "/v2", "--id", "2_b", "--big", "爬了/800级台阶", "--keep-from", td + "/v1")
    assert r.returncode == 0, r.stdout + r.stderr
    with open(td + "/v2/covers.json", encoding="utf-8") as f:
        assert [c["id"] for c in json.load(f)["covers"]] == ["2_b", "1_a"]
    sizes = [Image.open(f"{td}/v2/{i}_{n}.jpg").size for i in ("1_a", "2_b") for n in FILES]
    assert sizes == [(1920, 1080), (1920, 1200), (360, 202), (168, 94)] * 2
print("ok")
