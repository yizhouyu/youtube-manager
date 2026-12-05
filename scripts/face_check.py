#!/usr/bin/env python3
"""Never cut a face: check covers / crops / split layouts for faces too close to an edge or a seam.

    ./venv/bin/python scripts/face_check.py <image>... [--seams x0,y0,x1,y1 ...] [--margin 0.10] [--head 0.6]

Faces come from macOS Vision (scripts/face_check.swift). Each face box is grown upward by `--head` × its
height (cap / hair above the detected face) and must stay `--margin` × its larger side clear of every frame
edge and of every seam. Seams are line segments in 0-1 fractions of the image (x0,y0,x1,y1, origin top-left),
e.g. a diagonal split from (0.44, 0) to (0, 0.78) is `--seams 0.44,0,0,0.78`. The same seams apply to every
image given (pass one layout's YouTube and B站 files together). Prints per face box the minimum distance to
the edges / seams and PASS or FAIL; exits 1 on any FAIL (2 if Vision could not read an image).
Rule: creator 2026-12-05 「你把我的头截了一半、脸截了一半。这种千万以后不要发生」 (SKILL "Never cut a face").
"""
import argparse
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def detect(paths):
    out = subprocess.run(["swift", os.path.join(HERE, "face_check.swift"), *paths],
                         capture_output=True, text=True, check=False)
    res = {}
    for line in out.stdout.splitlines():
        line = line.strip()
        if line.startswith("{"):
            d = json.loads(line)
            res[d["path"]] = d
    return res


def seg_rect_dist(seg, rect):
    """Distance between a segment and an axis-aligned rectangle (0 if they touch or cross)."""
    (ax, ay, bx, by), (x0, y0, x1, y1) = seg, rect

    def pt_rect(px, py):
        dx = max(x0 - px, 0, px - x1)
        dy = max(y0 - py, 0, py - y1)
        return (dx * dx + dy * dy) ** 0.5

    def pt_seg(px, py, s):
        sx, sy, ex, ey = s
        vx, vy = ex - sx, ey - sy
        L = vx * vx + vy * vy
        t = 0.0 if L == 0 else max(0.0, min(1.0, ((px - sx) * vx + (py - sy) * vy) / L))
        qx, qy = sx + t * vx, sy + t * vy
        return ((px - qx) ** 2 + (py - qy) ** 2) ** 0.5

    def cross(s, t):
        def orient(p, q, r):
            return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
        p1, p2, p3, p4 = (s[0], s[1]), (s[2], s[3]), (t[0], t[1]), (t[2], t[3])
        d1, d2, d3, d4 = orient(p3, p4, p1), orient(p3, p4, p2), orient(p1, p2, p3), orient(p1, p2, p4)
        return (d1 * d2 < 0) and (d3 * d4 < 0)

    edges = [(x0, y0, x1, y0), (x1, y0, x1, y1), (x1, y1, x0, y1), (x0, y1, x0, y0)]
    if pt_rect(ax, ay) == 0 or pt_rect(bx, by) == 0 or any(cross(seg, e) for e in edges):
        return 0.0
    corners = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    return min([pt_rect(ax, ay), pt_rect(bx, by)] + [pt_seg(cx, cy, seg) for cx, cy in corners])


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("images", nargs="+")
    ap.add_argument("--seams", nargs="*", default=[], help="x0,y0,x1,y1 in 0-1 fractions (origin top-left)")
    ap.add_argument("--margin", type=float, default=0.10, help="required clearance × the face box's larger side")
    ap.add_argument("--head", type=float, default=0.6, help="grow the face box upward by this × its height")
    a = ap.parse_args(argv)
    seams = [tuple(float(v) for v in s.split(",")) for s in a.seams]
    paths = [os.path.abspath(p) for p in a.images]
    found = detect(paths)
    worst = 0
    for p in paths:
        d = found.get(p)
        if not d or not d.get("w"):
            print(f"{os.path.basename(p)}: ERROR could not read image")
            worst = max(worst, 2)
            continue
        faces = d["faces"]
        print(f"{os.path.basename(p)}: {len(faces)} face(s)")
        for x0, y0, x1, y1 in faces:
            h = y1 - y0
            box = (x0, y0 - a.head * h, x1, y1)          # face + head above it
            need = a.margin * max(x1 - x0, h)
            edge = min(box[0], box[1], 1 - box[2], 1 - box[3])
            seam = min((seg_rect_dist(s, box) for s in seams), default=None)
            ok = edge >= need and (seam is None or seam >= need)
            if not ok:
                worst = max(worst, 1)
            seam_s = "" if seam is None else f"  seam {seam:.3f}"
            print(f"  face [{x0:.2f},{y0:.2f},{x1:.2f},{y1:.2f}]  edge {edge:.3f}{seam_s}  need {need:.3f}  "
                  f"{'PASS' if ok else 'FAIL'}")
    return worst


if __name__ == "__main__":
    sys.exit(main())
