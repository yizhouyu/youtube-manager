#!/usr/bin/env python3
"""Post-publish follow-ups for scheduled long videos.

Once a scheduled long video goes public, three things still need doing:
  1. post the channel's pinned-comment question (API),
  2. pin it (browser only: watch page ⋮ → Pin),
  3. set each of its Shorts' "Related video" to the long (browser only: Studio).

State lives in sessions/FOLLOWUPS.json:
  {"items": [{"ep": "118", "long": "<id>", "pin_text": "...", "shorts": ["<id>", ...],
              "comment": null, "pinned": false, "related_done": []}]}
"long" may be "ids:<path to youtube_ids.json>" (resolved to its "long" key, Shorts from "shorts_keys").

Usage:
  scripts/post_publish_followups.py --due      exit 0 if a public long has pending work, else 1 (Orca precheck)
  scripts/post_publish_followups.py --post     post missing comments on public longs, print pending browser tasks
  scripts/post_publish_followups.py --tasks    print pending browser tasks as JSON (no writes)
  scripts/post_publish_followups.py --alerts   print view / unanswered-comment alerts (stdout; why a video wasn't judged → stderr)
  scripts/post_publish_followups.py --mark <long> pinned
  scripts/post_publish_followups.py --mark <long> related <short>
"""
import datetime as dt
import json
import re
import statistics
import sys
import warnings
from pathlib import Path
from zoneinfo import ZoneInfo

warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
STATE = ROOT / "sessions" / "FOLLOWUPS.json"


def load():
    return json.loads(STATE.read_text())


def save(d):
    STATE.write_text(json.dumps(d, ensure_ascii=False, indent=1))


def resolve(item):
    """Fill long / shorts from a youtube_ids.json reference once the chain has recorded them."""
    if str(item.get("long", "")).startswith("ids:"):
        p = Path(item["long"][4:])
        if p.exists():
            ids = json.loads(p.read_text())
            if ids.get("long"):
                item["long"] = ids["long"]
                if not item.get("shorts"):
                    item["shorts"] = [ids[k] for k in ids.get("shorts_keys", []) if ids.get(k)]
    return item


def yt():
    from src.auth.youtube_auth import YouTubeAuthenticator
    return YouTubeAuthenticator().get_youtube_service()


def public_set(svc, ids):
    ids = [i for i in ids if i and not i.startswith("ids:")]
    out = set()
    for i in range(0, len(ids), 50):
        for v in svc.videos().list(part="status", id=",".join(ids[i:i + 50])).execute()["items"]:
            if v["status"]["privacyStatus"] == "public":
                out.add(v["id"])
    return out


def pending(d, pub):
    tasks = []
    for it in d["items"]:
        if it["long"] not in pub:
            continue
        if not it.get("comment"):
            tasks.append({"ep": it["ep"], "long": it["long"], "do": "post_comment"})
        elif not it.get("pinned"):
            tasks.append({"ep": it["ep"], "long": it["long"], "do": "pin", "comment": it["comment"],
                          "text": it["pin_text"],
                          "url": f"https://www.youtube.com/watch?v={it['long']}&lc={it['comment']}"})
        for s in it.get("shorts", []):
            if s not in it.get("related_done", []):
                tasks.append({"ep": it["ep"], "long": it["long"], "do": "related", "short": s,
                              "url": f"https://studio.youtube.com/video/{s}/edit"})
    return tasks


def main():
    a = sys.argv[1:]
    d = load()
    d["items"] = [resolve(it) for it in d["items"]]
    save(d)
    if a[:1] == ["--mark"]:
        long, what = a[1], a[2]
        for it in d["items"]:
            if it["long"] == long:
                if what == "pinned":
                    it["pinned"] = True
                elif what == "related":
                    it.setdefault("related_done", []).append(a[3])
        save(d)
        return 0
    svc = yt()
    pub = public_set(svc, [it["long"] for it in d["items"]])
    if a[:1] == ["--post"]:
        ch = svc.channels().list(part="id", mine=True).execute()["items"][0]["id"]
        for it in d["items"]:
            if it["long"] in pub and not it.get("comment"):
                r = svc.commentThreads().insert(part="snippet", body={"snippet": {
                    "channelId": ch, "videoId": it["long"],
                    "topLevelComment": {"snippet": {"textOriginal": it["pin_text"]}}}}).execute()
                it["comment"] = r["id"]
                save(d)
                print(f"posted comment on {it['ep']} {it['long']}")
    tasks = pending(d, pub)
    if a[:1] == ["--alerts"]:
        found, notes = alerts(svc)
        for x in notes:
            print(f"（说明，不是提醒，不用记进 ALERTS.md）{x}", file=sys.stderr)
        print("\n".join(found) if found else "no alerts")
        return 0
    if a[:1] == ["--due"]:
        # run the automation on publish days, and on any day with a new alert
        return 0 if tasks or new_alerts(svc) else 1
    print(json.dumps(tasks, ensure_ascii=False, indent=1))
    return 0


ALERTS = ROOT / "sessions" / "ALERTS.md"
# Comments he already acknowledged with a creator heart (the API can't see hearts); one comment id per line.
ACKED = ROOT / "sessions" / "ACKED_COMMENTS.md"


# View check: every video is measured by its own first two days, never by lifetime views.
PT = ZoneInfo("America/Los_Angeles")  # YouTube Analytics cuts days at midnight Pacific
JUDGE_DAYS = 7        # judge videos published in the last N days (Analytics lags 2-3 days)
BASELINE = 10         # compare with up to N earlier videos of the same kind
MIN_BASELINE = 5      # fewer than this: no verdict
SAME_HOUR = 3         # earlier videos must have gone public within N hours of the same time of day,
                      # because day one is partial (06:00 PT leaves 18 h, 18:00 PT leaves 6 h)
KINDS = {"long": "长视频", "short": "Shorts"}


def recent_uploads(svc, playlist, pages=4):
    """Public uploads, newest first: [{id, title, published (PT), seconds}]."""
    ids, token = [], None
    for _ in range(pages):
        r = svc.playlistItems().list(part="contentDetails", playlistId=playlist, maxResults=50, pageToken=token).execute()
        ids += [i["contentDetails"]["videoId"] for i in r["items"]]
        token = r.get("nextPageToken")
        if not token:
            break
    ids, out = list(dict.fromkeys(ids)), []  # pages can overlap
    for i in range(0, len(ids), 50):
        for v in svc.videos().list(part="snippet,contentDetails,status", id=",".join(ids[i:i + 50])).execute()["items"]:
            if v["status"]["privacyStatus"] != "public":
                continue
            n = dict((u, int(x)) for x, u in re.findall(r"(\d+)([DHMS])", v["contentDetails"]["duration"]))
            out.append({"id": v["id"], "title": v["snippet"]["title"],
                        "published": dt.datetime.fromisoformat(v["snippet"]["publishedAt"].replace("Z", "+00:00")).astimezone(PT),
                        "seconds": n.get("D", 0) * 86400 + n.get("H", 0) * 3600 + n.get("M", 0) * 60 + n.get("S", 0)})
    return sorted(out, key=lambda v: v["published"], reverse=True)


class Analytics:
    """The three read-only YouTube Analytics lookups the view check needs."""

    def __init__(self, svc):
        from googleapiclient.discovery import build
        self.api = build("youtubeAnalytics", "v2", http=svc._http)  # same sign-in and proxy as svc

    def rows(self, start, end, dimensions, **kw):
        return self.api.reports().query(ids="channel==MINE", startDate=str(start), endDate=str(end), metrics="views",
                                        dimensions=dimensions, **kw).execute().get("rows") or []

    def last_day(self, today):
        """Newest day Analytics has finished for the channel, or None."""
        days = [r[0] for r in self.rows(today - dt.timedelta(days=14), today, "day")]
        return dt.date.fromisoformat(max(days)) if days else None

    def of_type(self, content_type, start, end):
        return {r[0] for r in self.rows(start, end, "video", filters=f"creatorContentType=={content_type}",
                                        sort="-views", maxResults=200)}

    def by_day(self, vid, start, end):
        return {dt.date.fromisoformat(r[0]): r[1] for r in self.rows(start, end, "day", filters=f"video=={vid}")}


def first_two_days(an, v, last):
    """Views on the publish day plus the next day (Pacific), or None when Analytics doesn't have them.
    Analytics may leave out a day with 0 views, so one missing day counts as 0; no rows at all means no data."""
    d0 = v["published"].date()
    d1 = d0 + dt.timedelta(days=1)
    if last is None or d1 > last:
        return None
    days = an.by_day(v["id"], d0, d1)
    return sum(days.values()) if days else None


def add_kinds(an, videos, today):
    """Sort into long / short. Over 3 min is always long; below that length can't tell, so ask Analytics."""
    unsure = [v for v in videos if v["seconds"] <= 180]
    for v in videos:
        v["kind"] = "long" if v["seconds"] > 180 else None
    if unsure:
        start = min(v["published"] for v in unsure).date()
        shorts, longs = an.of_type("shorts", start, today), an.of_type("videoOnDemand", start, today)
        for v in unsure:
            v["kind"] = "short" if v["id"] in shorts else "long" if v["id"] in longs else None


def hours_apart(a, b):
    """Difference in time of day (Pacific). 23:00 and 01:00 count as far apart: their first days differ by 22 h."""
    x, y = (t.hour + t.minute / 60 for t in (a, b))
    return abs(x - y)


def compare_views(an, videos, now):
    """One dict per video of the last JUDGE_DAYS days: views, median, n, verdict (high / low / ok / None), reason."""
    today = now.astimezone(PT).date()
    last = an.last_day(today)
    add_kinds(an, videos, today)
    cache = {}

    def views(v):
        if v["id"] not in cache:
            cache[v["id"]] = first_two_days(an, v, last)
        return cache[v["id"]]

    out = []
    for v in videos:
        if (today - v["published"].date()).days > JUDGE_DAYS:
            continue
        r = {**v, "views": views(v), "median": None, "n": 0, "verdict": None, "reason": None}
        out.append(r)
        if r["views"] is None or v["kind"] is None:
            r["reason"] = f"头两天的数据还没出来（YouTube Analytics 目前到 {last or '无数据'}）"
            continue
        base = []
        for o in sorted(videos, key=lambda o: o["published"], reverse=True):
            if len(base) == BASELINE:
                break
            if o["kind"] == v["kind"] and o["published"] < v["published"] \
                    and hours_apart(o["published"], v["published"]) <= SAME_HOUR and views(o) is not None:
                base.append(views(o))
        r["n"] = len(base)
        if len(base) < MIN_BASELINE:
            r["reason"] = f"能比的旧片太少（同类型、发布钟点相近、有头两天数据的不到 {MIN_BASELINE} 期）"
            continue
        r["median"] = med = statistics.median(base)
        if not med:
            r["reason"] = "旧片头两天的中间值是 0，没法比"
        else:
            r["verdict"] = "high" if r["views"] >= 2 * med else "low" if r["views"] <= 0.5 * med else "ok"
    return out


def view_alerts(results):
    """(alert lines, notes on videos that weren't judged). A line starts with its mark and video id, see view_key."""
    lines, waiting = [], {}
    for r in results:
        name = f"「{r['title'][:30]}」"
        if r["reason"]:
            waiting.setdefault(r["reason"], []).append(name)
        elif r["verdict"] in ("high", "low"):
            high, short = r["verdict"] == "high", r["kind"] == "short"
            todo = ("可以加推" if short else "可以加推（Shorts、社区帖）") if high else ("看看开头和标题" if short else "看看封面和标题")
            lines.append(f"{'🔥 偏高' if high else '⚠️ 偏低'}｜{r['id']}｜{KINDS[r['kind']]}{name}头两天 {r['views']} 次播放，"
                         f"前 {r['n']} 期同样头两天的中间值是 {r['median']:g}：{todo}")
    return lines, [f"没判断播放量高低：{why}：{'、'.join(names)}" for why, names in waiting.items()]


def view_key(line):
    """The part of a view alert that stays the same when Analytics revises the numbers."""
    return "｜".join(line.split("｜")[:2])


def alerts(svc, now=None, analytics=Analytics):
    """Exception-only checks (2026-11-08): a new video whose first two days are far above/below the first two days
    of earlier videos of its kind (2026-12-29; view alerts already in ALERTS.md are left out), and viewer comments
    on recent long videos with no reply from the channel. Returns (alerts, notes)."""
    ch = svc.channels().list(part="id,contentDetails", mine=True).execute()["items"][0]
    me, up = ch["id"], ch["contentDetails"]["relatedPlaylists"]["uploads"]
    ids = [i["contentDetails"]["videoId"] for i in svc.playlistItems().list(
        part="contentDetails", playlistId=up, maxResults=50).execute()["items"]]
    vids = svc.videos().list(part="snippet,statistics,contentDetails,status", id=",".join(ids)).execute()["items"]
    now = now or dt.datetime.now(dt.timezone.utc)

    def age_h(v):
        return (now - dt.datetime.fromisoformat(v["snippet"]["publishedAt"].replace("Z", "+00:00"))).total_seconds() / 3600

    longs = [v for v in vids if v["status"]["privacyStatus"] == "public"
             and "M" in v["contentDetails"]["duration"] and not v["contentDetails"]["duration"].startswith("PT0M")]
    try:
        out, notes = view_alerts(compare_views(analytics(svc), recent_uploads(svc, up), now))
    except Exception as e:  # the comment check below must still run
        out, notes = [], [f"没判断播放量高低：读取 YouTube 数据出错（{type(e).__name__}: {str(e)[:150]}）"]
    seen = ALERTS.read_text() if ALERTS.exists() else ""
    out = [x for x in out if view_key(x) not in seen]
    acked = ACKED.read_text() if ACKED.exists() else ""
    for v in sorted(longs, key=age_h)[:10]:
        try:
            th = svc.commentThreads().list(part="snippet,replies", videoId=v["id"], maxResults=50).execute()["items"]
        except Exception:
            continue
        for t in th:
            top = t["snippet"]["topLevelComment"]["snippet"]
            if top.get("authorChannelId", {}).get("value") == me or t["id"] in acked:
                continue
            replied = any(r["snippet"].get("authorChannelId", {}).get("value") == me
                          for r in (t.get("replies") or {}).get("comments", []))
            if not replied:
                out.append(f"💬 unanswered on {v['snippet']['title'][:24]}: 「{top['textOriginal'][:60]}」 https://www.youtube.com/watch?v={v['id']}&lc={t['id']}")
    return out, notes


def new_alerts(svc):
    """True when alerts() finds something not already listed in sessions/ALERTS.md (written by the automation)."""
    seen = ALERTS.read_text() if ALERTS.exists() else ""
    return any(x[:80] not in seen for x in alerts(svc)[0])


if __name__ == "__main__":
    sys.exit(main())
