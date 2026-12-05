"""Find raw clips that may play upside down / sideways (DJI Pocket gimbal flips, phone tilts).

Usage: ./venv/bin/python scripts/orient_check.py "<project>" [--all] [--keep]

For every raw clip whose display matrix (stream side data "rotation") is not 0 — or every clip with --all —
grab one frame as STORED (-noautorotate) and one AS DISPLAYED (rotation applied), and compare upright cues:
  * macOS Vision text recognition (scripts/orient_check.swift): readable text, weighted by confidence;
  * Vision face detection: faces are found far more reliably the right way up;
  * sky cue: in outdoor frames the top band is brighter / bluer than the bottom band.
Prints one line per clip: UPRIGHT-AS-DISPLAYED (the flag is right), FLIPPED (the flag makes it wrong: put the clip
in the EDL "noautorotate" list), or UNSURE (no text, faces or sky — e.g. a top-down shot of a plate: look at it).
DJI metadata: the djmd track of an Osmo Pocket 3 holds per-frame ISO, zoom ratio and white balance only — no
gimbal pitch/attitude (checked 2026-12-05 on ep 137); the dbgi track is ISP debug data. So a top-down shot is
reported as a hint ("pitch unknown") and the decision rests on the image cues. Frames go to a temp dir
(--keep prints it so you can open them)."""
import json, os, subprocess, sys, tempfile, glob
import numpy as np
from PIL import Image

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SWIFT = os.path.join(REPO, "scripts", "orient_check.swift")


def rotation(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream_side_data=rotation", "-of", "csv=p=0", path], capture_output=True, text=True).stdout
    vals = [v.strip() for v in out.split() if v.strip()]
    return int(float(vals[0])) if vals else 0


def duration(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                         capture_output=True, text=True).stdout.strip()
    return float(out or 0)


def grab(path, t, out, raw):
    cmd = ["ffmpeg", "-v", "error", "-y"] + (["-noautorotate"] if raw else []) + \
          ["-ss", f"{t:.2f}", "-i", path, "-frames:v", "1", "-vf", "scale=1280:-2", out]
    subprocess.run(cmd, check=True)
    im = Image.open(out)  # drop any EXIF orientation ffmpeg copied from the display matrix
    Image.frombytes(im.mode, im.size, im.tobytes()).save(out)


def sky(path):
    a = np.asarray(Image.open(path).convert("RGB")).astype(float)
    h = a.shape[0]
    top, bot = a[: h // 4], a[-h // 4:]
    lum = lambda x: (0.299 * x[..., 0] + 0.587 * x[..., 1] + 0.114 * x[..., 2]).mean()
    blue = lambda x: (x[..., 2] - x[..., 0]).mean()
    return (lum(top) - lum(bot)) / 255 + (blue(top) - blue(bot)) / 255


def vision(paths):
    out = subprocess.run(["swift", SWIFT] + paths, capture_output=True, text=True).stdout
    return {d["path"]: d for d in (json.loads(l) for l in out.splitlines() if l.startswith("{"))}


def score(v, s):
    return v["text_conf"] / 10 + 2 * v["face_conf"] + 2 * s


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    proj = args[0]
    raw_dir = os.path.join(proj, "01 - Unedited")
    clips = sorted(glob.glob(os.path.join(raw_dir, "*.MP4")) + glob.glob(os.path.join(raw_dir, "*.mp4"))
                   + glob.glob(os.path.join(raw_dir, "*.MOV")) + glob.glob(os.path.join(raw_dir, "*.mov")))
    td = tempfile.mkdtemp(prefix="orient_")
    rows = []
    for c in clips:
        rot = rotation(c)
        if rot == 0 and "--all" not in sys.argv:
            continue
        d = duration(c)
        if d <= 0:
            continue
        stem = os.path.splitext(os.path.basename(c))[0]
        frames = []
        for k, t in enumerate([d * 0.3, d * 0.7]):
            a = os.path.join(td, f"{stem}_{k}_displayed.png")
            b = os.path.join(td, f"{stem}_{k}_stored.png")
            grab(c, t, a, raw=False)
            grab(c, t, b, raw=True)
            frames += [a, b]
        rows.append((stem, rot, frames))
    v = vision([f for _, _, fs in rows for f in fs])
    print(f"{'clip':34} {'rot':>5}  verdict                 cues (displayed vs stored)")
    for stem, rot, fs in rows:
        disp = sum(score(v.get(f, {"text_conf": 0, "face_conf": 0}), sky(f)) for f in fs[0::2])
        stor = sum(score(v.get(f, {"text_conf": 0, "face_conf": 0}), sky(f)) for f in fs[1::2])
        cues = sum(v.get(f, {}).get("text_chars", 0) + 3 * v.get(f, {}).get("faces", 0) for f in fs)
        if rot == 0:
            verdict = "UPRIGHT" if disp >= stor else "UNSURE (stored looks better?)"
        elif cues == 0 and abs(disp - stor) < 0.3:
            verdict = "UNSURE (no text/faces/sky; top-down? look)"
        elif disp > stor + 0.15:
            verdict = "UPRIGHT-AS-DISPLAYED" + (" (brightness cue only: glance at it)" if cues == 0 else "")
        elif stor > disp + 0.15:
            verdict = "FLIPPED -> noautorotate" + (" (brightness cue only: glance at it)" if cues == 0 else "")
        else:
            verdict = "UNSURE (cues disagree; look)"
        print(f"{stem:34} {rot:>5}  {verdict:23} {disp:+.2f} vs {stor:+.2f}  text/face cues {cues}")
    if "--keep" in sys.argv:
        print("frames:", td)


if __name__ == "__main__":
    main()
