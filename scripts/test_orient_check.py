"""Regression test for scripts/orient_check.rotation(): clips known (2026-12-05) to carry a non-zero
display-matrix rotation must be listed. Cases are skipped when the episode folder is not on this machine."""
import glob, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import orient_check as O

D = os.path.expanduser("~/Desktop")
CASES = {
    "132 - Acatenango Volcano": {"0588": 90, "0594": -180, "0611": 90, "0632": 90, "0643": 90, "0669": 90, "0670": 90},
    "134 - Flores & Tikal": {"0827": 90, "0867": -180},
    "135 - Belize Border & Xunantunich": {"0920": 90, "0957": 90},
    "136 - Green Iguana & Chocolate": {"0007": -90, "0021": -90, "0053": -90},
    "137 - Great Blue Hole": {"0063": -180},
}
ok = bad = skipped = 0
for ep, want in CASES.items():
    raw = os.path.join(D, ep, "01 - Unedited")
    if not os.path.isdir(raw):
        skipped += 1
        continue
    for num, rot in want.items():
        hits = glob.glob(os.path.join(raw, f"*_{num}_*.MP4"))
        if not hits:
            skipped += 1
            continue
        got = O.rotation(hits[0])
        if got == rot:
            ok += 1
        else:
            bad += 1
            print(f"FAIL {ep} {num}: want {rot}, got {got}")
print(f"orient_check rotation: {ok} ok, {bad} failed, {skipped} skipped")
sys.exit(1 if bad else 0)
