#!/usr/bin/env python3
"""View check of post_publish_followups: first two days against first two days, on made-up data (no network)."""
import datetime as dt
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import post_publish_followups as f  # noqa: E402

NOW = dt.datetime(2026, 12, 29, 7, 30, tzinfo=f.PT)
LAST = dt.date(2026, 12, 27)
fails = []


def check(name, ok, got=""):
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else f"  {got}"))
    if not ok:
        fails.append(name)


class Fake:
    """views: {id: {day offset from publish: views}}; types: {id: content type} for videos up to 3 min."""

    def __init__(self, videos, views, types=None, last=LAST):
        self.v, self.views, self.types, self.last = {v["id"]: v for v in videos}, views, types or {}, last

    def last_day(self, today):
        return self.last

    def of_type(self, content_type, start, end):
        return {k for k, t in self.types.items() if t == content_type}

    def by_day(self, vid, start, end):
        d0 = self.v[vid]["published"].date()
        days = {d0 + dt.timedelta(days=n): x for n, x in self.views.get(vid, {}).items()}
        return {d: x for d, x in days.items() if start <= d <= end and d <= self.last}


def video(vid, month, day, hour=7, seconds=600):
    return {"id": vid, "title": f"片子{vid}", "published": dt.datetime(2026, month, day, hour, tzinfo=f.PT), "seconds": seconds}


def old(n=6, prefix="old", hour=7, seconds=600):
    return [video(f"{prefix}{i}", 12, 1 + i, hour, seconds) for i in range(n)]


def run(videos, views, **kw):
    res = f.compare_views(Fake(videos, views, **kw), videos, NOW)
    return {r["id"]: r for r in res}, *f.view_alerts(res)


# each old video: 60 + 40 in the first two days, then thousands later
OLD = {f"old{i}": {0: 60, 1: 40, 2: 900, 9: 5000} for i in range(6)}
new = video("new", 12, 24)

r, lines, notes = run([new] + old(), {**OLD, "new": {0: 20, 1: 25, 2: 300}})
check("low against same-age videos is reported", r["new"]["verdict"] == "low" and len(lines) == 1 and "偏低" in lines[0], lines)
check("views are day 1 + day 2 only, for new and old", (r["new"]["views"], r["new"]["median"]) == (45, 100), r["new"])
check("line is in Chinese with both numbers", "头两天 45 次" in lines[0] and "中间值是 100" in lines[0], lines)

r, lines, notes = run([new] + old(), {**OLD, "new": {0: 50, 1: 40}})
check("big lifetime totals of old videos don't matter", r["new"]["verdict"] == "ok" and not lines and not notes, (lines, notes))

r, lines, notes = run([new] + old(), {**OLD, "new": {0: 150, 1: 50}})
check("double the median is reported as high", len(lines) == 1 and "偏高" in lines[0], lines)

fresh = video("new", 12, 27)
r, lines, notes = run([fresh] + old(), {**OLD, "new": {0: 1}})
check("second day not in Analytics yet: no alert, reason given", not lines and len(notes) == 1 and "还没出来" in notes[0], (lines, notes))
r, lines, notes = run([new] + old(), OLD)
check("no rows at all: no alert, reason given", not lines and len(notes) == 1 and "还没出来" in notes[0], (lines, notes))
r, lines, notes = run([new] + old(), {**OLD, "new": {0: 1}}, last=None)
check("Analytics empty for the whole channel: no alert", not lines and len(notes) == 1, (lines, notes))
r, lines, notes = run([new] + old(), {**OLD, "new": {0: 10}})
check("one left-out day on a finished date counts as 0", r["new"]["views"] == 10 and len(lines) == 1, r["new"])

r, lines, notes = run([new] + old(4), {**OLD, "new": {0: 1, 1: 1}})
check("too few old videos: no alert, reason given", not lines and "旧片太少" in notes[0], (lines, notes))
r, lines, notes = run([new] + old(), {"old0": OLD["old0"], "new": {0: 1, 1: 1}})
check("old videos without data don't count as samples", not lines and r["new"]["n"] == 1 and "旧片太少" in notes[0], (r, notes))
r, lines, notes = run([new] + old(hour=18), {**OLD, "new": {0: 1, 1: 1}})
check("old videos published at another time of day aren't used", not lines and r["new"]["n"] == 0, r["new"])

shorts = old(prefix="s", hour=9, seconds=30)
SH = {f"s{i}": {0: 600, 1: 400} for i in range(6)}
ns, nl = video("ns", 12, 24, 9, 70), video("nl", 12, 25, 7, 150)  # 70 s Short, 150 s horizontal video
types = {**{f"s{i}": "shorts" for i in range(6)}, "ns": "shorts", "nl": "videoOnDemand"}
r, lines, notes = run([nl, ns] + old() + shorts, {**OLD, **SH, "ns": {0: 200, 1: 100}, "nl": {0: 60, 1: 40}}, types=types)
check("Shorts are compared with Shorts", (r["ns"]["median"], r["ns"]["verdict"]) == (1000, "low"), r["ns"])
check("a short horizontal video is compared with longs", (r["nl"]["median"], r["nl"]["verdict"]) == (100, "ok"), r["nl"])
check("only the Short is reported, and named as one", len(lines) == 1 and "Shorts" in lines[0], lines)
r, lines, notes = run([ns] + shorts, {**SH, "ns": {0: 1, 1: 1}}, types={})
check("type unknown: no alert", not lines and notes, (lines, notes))

r, lines, notes = run([video("new", 12, 20)] + old(), {**OLD, "new": {0: 1, 1: 1}})
check("videos older than a week are left alone", not r and not lines and not notes, r)
many = [video(f"m{i}", 11, 1 + i) for i in range(20)]
r, lines, notes = run([new] + many, {**{f"m{i}": {0: i, 1: 0} for i in range(20)}, "new": {0: 14, 1: 0}})
check("only the 10 latest earlier videos count", (r["new"]["n"], r["new"]["median"]) == (10, 14.5), r["new"])


# alerts(): the comment check, the dedupe against ALERTS.md and failures, with a fake YouTube service
class Call:
    def __init__(self, data):
        self.data = data

    def execute(self):
        return self.data


class Svc:
    """One new long, six old ones, and one unanswered viewer comment on the new one."""

    def __init__(self, videos):
        self.items = [{"id": v["id"], "status": {"privacyStatus": "public"}, "contentDetails": {"duration": "PT10M"},
                       "statistics": {"viewCount": "9999"},
                       "snippet": {"title": v["title"], "publishedAt": v["published"].astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}}
                      for v in videos]

    def __getattr__(self, name):
        return lambda: type("R", (), {"list": staticmethod(lambda **kw: Call(self.answer(name, kw)))})

    def answer(self, name, kw):
        if name == "channels":
            return {"items": [{"id": "me", "contentDetails": {"relatedPlaylists": {"uploads": "UU"}}}]}
        if name == "playlistItems":
            return {"items": [{"contentDetails": {"videoId": v["id"]}} for v in self.items]}
        if name == "videos":
            return {"items": self.items}
        top = {"id": "c1", "snippet": {"topLevelComment": {"snippet": {"textOriginal": "好看", "authorChannelId": {"value": "x"}}}}}
        return {"items": [top] if kw["videoId"] == "new" else []}


tmp = Path(tempfile.mkdtemp(prefix="followups-test-"))
f.ALERTS, f.ACKED = tmp / "ALERTS.md", tmp / "ACKED.md"
vids = [new] + old()
low = Fake(vids, {**OLD, "new": {0: 20, 1: 25}})
found, notes = f.alerts(Svc(vids), NOW, lambda svc: low)
check("alerts(): view alert and comment alert together", [x[0] for x in found] == ["⚠", "💬"], found)
f.ALERTS.write_text(found[0])
low.views["new"][1] = 26
found, notes = f.alerts(Svc(vids), NOW, lambda svc: low)
check("a recorded view alert isn't repeated when the number is revised", [x[0] for x in found] == ["💬"], found)


def broken(svc):
    raise RuntimeError("no analytics")


found, notes = f.alerts(Svc(vids), NOW, broken)
check("Analytics down: comments still checked, reason given", [x[0] for x in found] == ["💬"] and "出错" in notes[0], (found, notes))
check("nothing written besides the test's own file", [p.name for p in tmp.iterdir()] == ["ALERTS.md"])

print(f"\n{len(fails)} failed" if fails else "\nall passed")
sys.exit(1 if fails else 0)
