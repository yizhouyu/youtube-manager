"""Narration caption chunks (render._vo_chunks): no orphan flashes, Latin spaces kept, sentences not merged."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from src.editor.render import _vo_chunks, VO_CAPTION_MAX


def chunks(t):
    return [c[2] for c in _vo_chunks(t, [i * 0.1 for i in range(len(t))], [i * 0.1 + 0.1 for i in range(len(t))])]


c = chunks("十字架山，以前叫 Cerro del Manchén，就在安提瓜老城的边上。")
assert c[0] == "十字架山，以前叫 Cerro del Manchén", c       # short clause joins, spaces kept
c = chunks("阿瓜在西班牙语里是“水”。1541年，它冲下一场泥石流，毁掉了旧首都，首都才搬到了安提瓜。")
assert c[0] == "阿瓜在西班牙语里是“水”", c                    # a sentence end is never merged across
assert c[1].startswith("1541年，它冲下"), c                     # the orphan year joins the next clause
assert all(len(x) <= VO_CAPTION_MAX for x in c), c
c = chunks("这道甜品叫 Rellenitos，传统的馅，是甜黑豆和巧克力。")
assert "Rellenitos" in c[0] and all(x.strip() == x for x in c), c
c = chunks("这一条条的叫 Pacaya，是一种棕榈树的花，裹上蛋液煎过，所以带点苦味。")
assert all(1 <= len(x) <= VO_CAPTION_MAX for x in c), c
c = chunks("1908年，探险家 Maler 爬上这座塔，记下了从顶上能望见 Benque Viejo 的白房子。")
assert not any(x.endswith("Benq") or x.startswith("ue") for x in c), c   # even split never cuts a Latin word
assert any("Benque Viejo" in x for x in c), c
print("ok", c)
