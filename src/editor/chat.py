"""Chat box on the review pages ("和 Agent 聊"): the creator types notes while watching, the agent answers in place.

Messages live in `02 - Export/edit/chat.jsonl` (one JSON per line), shared by both pages of a project.
Each creator message carries where he was: the raw clip + time (footage page) or the cut time (review page).

Two ways to send (creator, 2026-10-02: he likes to batch notes while watching):
  「评论」 (Shift+Enter)      -> stored with `status: "pending"`; shown as 「待交给 Agent」; does NOT wake the agent.
  「交给 Agent」 (Enter)      -> the typed note (if any) plus every pending note become `status: "sent"` with one
                                 `batch` number (max+1); the watcher announces them together.
Messages without `status` (older ones, Agent replies, posts from an old page) count as sent.

    python -m src.editor.chat "<project>" watch            # stream handed-over creator messages (for Monitor):
                                                           #   CHAT #5 [where] text                 (one message)
                                                           #   CHAT BATCH b3 (3 条): #5 [..] a ‖ #6 [..] b ‖ ...
                                                           # pending notes print nothing until handed over;
                                                           # while it runs it keeps a heartbeat in edit/chat.listening
    python -m src.editor.chat "<project>" reply "text"     # post this agent's answer (Claude Code / Codex auto-detected)
    python -m src.editor.chat "<project>" tail [N]         # print the last N messages

Pages: register(app, get_project) adds GET/POST /api/chat and GET /api/chat/status; inject(page) adds the
widget before </body>. The widget shows 「Agent 在听」 while a `watch` heartbeat is fresh (< 8 s old).
POST /api/chat takes `mode`: "comment" (pending), "handoff" (text optional; hands over all pending), or none
(an old page: sent at once). /api/chat/status also lists the `pending` ids, so a page sees notes handed over
from the other page turn ✓.
A page sets `window.chatCtx = () => ({clip, clip_t} | {cut_t} | {short, short_t})` so messages carry the current position.
Box notes (审片 app, Q6): when the page also sets `window.chatVideo = () => <video>`, the 「框选」 button lets him drag a
rectangle on the picture; it goes out with the next note as `ctx.box = [x, y, w, h]` (0-1 of the frame) and is drawn
again when he clicks that note's time. GET /api/chat/jump maps the playhead between cut and raw (locate.jump).

Fullscreen with the chat: a page marks the element to make fullscreen with `data-fsroot` (it holds the
video and the rail) and its rail with `data-fsrail`, and calls `cbFs.toggle()` for its fullscreen button / F
key. In fullscreen the root turns dark and gets class `fs` plus `fs-rail` (chat in a column on the right) or
`fs-float` (video full width, chat in a draggable translucent panel; `fs-min` = folded to a bubble with the
listening dot and an unread count). C switches rail/float; the choice and the panel position are remembered.
The page hides whatever else is inside its root under `.fs`; a `cbfs` window event fires on every change (for the
page's own fullscreen icon). `cbFs.sim(true)` fakes fullscreen for screenshots.
"""
from . import theme
import fcntl
import json
import re
import os
import signal
import sys
import time

from . import edl as E


def path(project):
    return os.path.join(E.edit_dir(project), "chat.jsonl")


LISTEN_FRESH = 8.0   # s: a heartbeat older than this means nobody is listening


def agent_role(env=None):
    """Identify the replying agent from its runtime environment, with an explicit override."""
    env = os.environ if env is None else env
    override = (env.get("CHAT_AGENT") or "").strip().lower().replace(" ", "-")
    if override in {"claude", "claude-code"}:
        return "claude"
    if override == "codex":
        return "codex"
    if any(env.get(k) for k in ("CODEX_SESSION_ID", "CODEX_THREAD_ID", "CODEX_VERSION")):
        return "codex"
    if any(env.get(k) for k in ("CLAUDECODE", "CLAUDE_CODE", "CLAUDE_CODE_ENTRYPOINT",
                                "CLAUDE_SESSION_ID", "CLAUDE_CODE_SESSION_ID")):
        return "claude"
    return "agent"


def heartbeat_path(project):
    return os.path.join(E.edit_dir(project), "chat.listening")


def beat(project, since):
    """Line 1: now (epoch s), line 2: when this watcher started. Written atomically."""
    p = heartbeat_path(project)
    with open(p + ".tmp", "w") as f:
        f.write(f"{time.time():.1f}\n{since:.1f}\n")
    os.replace(p + ".tmp", p)


def listening(project):
    try:
        with open(heartbeat_path(project)) as f:
            parts = f.read().split()
        last = float(parts[0])
        since = float(parts[1]) if len(parts) > 1 else None
    except (OSError, ValueError, IndexError):
        return {"listening": False, "since": None}
    live = time.time() - last < LISTEN_FRESH
    return {"listening": live, "since": since if live else None, "last": last}


PENDING, SENT, DELETED = "pending", "sent", "deleted"


def status(m):
    """'pending' = a 评论 not handed over yet; 'deleted' = a pending note he deleted (kept as a tombstone so ids are
    never reused); anything else (incl. messages without the field) = 'sent'."""
    st = m.get("status")
    return st if st in (PENDING, DELETED) else SENT


def visible(ms):
    return [m for m in ms if status(m) != DELETED]


def load(project):
    try:
        with open(path(project), encoding="utf-8") as f:
            fcntl.flock(f, fcntl.LOCK_SH)   # never read half of a rewrite (handoff / react)
            return [json.loads(l) for l in f if l.strip()]
    except FileNotFoundError:
        return []


def _now():
    return time.strftime("%Y-%m-%d %H:%M:%S")


def _new(ms, role, text, ctx=None, st=None):
    # max id + 1, so deleted lines never cause reuse
    msg = {"id": max([m.get("id", 0) for m in ms] or [0]) + 1, "role": role, "text": text.strip(), "ts": _now()}
    if ctx:
        msg["ctx"] = ctx
    if st:
        msg["status"] = st
    if role in {"claude", "codex", "agent"}:
        msg["by"] = os.environ.get("CHAT_SENDER") or f"{role} · pid {os.getppid()} · {os.path.basename(os.getcwd())}"
    return msg


def post(project, role, text, ctx=None, status=None):
    """Append one message. status=PENDING for a 「评论」 draft; None = sent (Agent replies, old pages)."""
    p = path(project)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "a+", encoding="utf-8") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        f.seek(0)
        msg = _new([json.loads(l) for l in f if l.strip()], role, text, ctx, status)
        f.write(json.dumps(msg, ensure_ascii=False) + "\n")
        fcntl.flock(f, fcntl.LOCK_UN)
    return msg


def _rewrite(project, fn):
    """Locked read-modify-write of the whole file. fn(msgs) edits the list in place and returns
    (changed, result); the file is rewritten only when changed."""
    p = path(project)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "a+", encoding="utf-8") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        f.seek(0)
        ms = [json.loads(l) for l in f if l.strip()]
        changed, res = fn(ms)
        if changed:
            f.seek(0); f.truncate()
            f.write("".join(json.dumps(m, ensure_ascii=False) + "\n" for m in ms))
            f.flush()
        fcntl.flock(f, fcntl.LOCK_UN)
    return res


def _set_react(project, msg_id, target):
    """Turn message msg_id into a reaction to `target` (rewrites that one line)."""
    def fn(ms):
        for m in ms:
            if m.get("id") == msg_id:
                m["react_to"] = target
        return True, None
    _rewrite(project, fn)


def pending_ids(ms):
    return [m["id"] for m in ms if m.get("role") == "creator" and status(m) == PENDING]


def edit_pending(project, msg_id, text=None, delete=False):
    """Edit or delete one of his pending 评论 (creator, 2026-10-15). Notes already handed over can't change:
    the agent may have read them. Returns the message, or None if it is not pending."""
    text = (text or "").strip()

    def fn(ms):
        for m in ms:
            if m.get("id") == msg_id and m.get("role") == "creator" and status(m) == PENDING:
                if delete:
                    m.update(status=DELETED, deleted_ts=_now())
                elif text:
                    m.update(text=text, edited_ts=_now())
                else:
                    return False, None
                return True, m
        return False, None
    return _rewrite(project, fn)


def handoff(project, text="", ctx=None):
    """「交给 Agent」: every pending creator note, plus `text` as a new note if given, becomes one batch.
    Returns {"batch": n | None, "ids": [...], "count": k, "message": the new note | None}."""
    text = (text or "").strip()

    def fn(ms):
        ids = pending_ids(ms)
        if not ids and not text:
            return False, {"batch": None, "ids": [], "count": 0, "message": None}
        b = max([m["batch"] for m in ms if isinstance(m.get("batch"), int)] or [0]) + 1
        ts = _now()
        for m in ms:
            if m["id"] in ids:
                m.update(status=SENT, batch=b, sent_ts=ts)
        new = None
        if text:
            new = _new(ms, "creator", text, ctx, SENT)
            new["batch"] = b
            ms.append(new)
            ids.append(new["id"])
        return True, {"batch": b, "ids": ids, "count": len(ids), "message": new}
    return _rewrite(project, fn)


def _where(ctx):
    if not ctx:
        return ""
    box = " ▭" if ctx.get("box") else ""
    if ctx.get("short"):
        return f"[Short {ctx['short']} @ {ctx.get('short_t') or 0:.1f}s{box}] "
    if ctx.get("final_t") is not None:   # 终版 tab (final_page.py): the full --final master, not a preview
        t = ctx["final_t"]
        return f"[终版 {int(t // 60)}:{t % 60:04.1f}{box}] "
    if ctx.get("clip"):
        return f"[原片 {ctx['clip']} @ {ctx.get('clip_t', 0):.1f}s{box}] "
    if ctx.get("cut_t") is not None:
        t = ctx["cut_t"]
        return f"[成片 {int(t // 60)}:{t % 60:04.1f}{box}] "
    return ""


def clean_box(ctx):
    """ctx.box must be [x, y, w, h], each 0-1 of the frame; anything else is dropped."""
    if "box" not in ctx:
        return ctx
    b = ctx.pop("box")
    if isinstance(b, list) and len(b) == 4 and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in b):
        x, y, w, h = (min(1.0, max(0.0, float(v))) for v in b)
        w, h = min(w, 1.0 - x), min(h, 1.0 - y)
        if w > 0 and h > 0:
            ctx["box"] = [round(x, 4), round(y, 4), round(w, 4), round(h, 4)]
    return ctx


def register(app, get_project):
    from flask import jsonify, request

    @app.get("/api/chat")
    def api_chat():
        after = request.args.get("after", type=int, default=0)
        return jsonify([m for m in visible(load(get_project())) if m["id"] > after])

    @app.get("/api/chat/project")
    def api_chat_project():   # which episode this page is (badge in fullscreen + tab title)
        return jsonify({"name": os.path.basename(os.path.normpath(get_project()))})

    @app.get("/api/chat/status")
    def api_chat_status():
        project = get_project()
        ms = load(project)
        return jsonify(dict(listening(project), pending=pending_ids(ms),
                            deleted=[m["id"] for m in ms if status(m) == DELETED],
                            texts={m["id"]: m["text"] for m in ms if status(m) == PENDING and m.get("role") == "creator"}))

    @app.post("/api/chat/edit")
    def api_chat_edit():
        body = request.get_json(silent=True) or {}
        mid, text = body.get("id"), body.get("text")
        if not isinstance(mid, int) or (text is not None and (not isinstance(text, str) or len(text) > 4000)):
            return jsonify({"ok": False}), 400
        m = edit_pending(get_project(), mid, text, delete=bool(body.get("delete")))
        return jsonify({"ok": m is not None, "message": m})

    @app.get("/api/chat/locate")
    def api_chat_locate():
        from .locate import locate
        mid = request.args.get("id", type=int)
        m = next((x for x in load(get_project()) if x.get("id") == mid), None)
        if not m:
            return jsonify({"t": None, "how": "missing"}), 404
        target = request.args.get("preview") or None
        if target and not re.fullmatch(r"preview-\d{8}-\d{6}\.mp4", target):
            target = None
        try:
            return jsonify(locate(get_project(), m, target))
        except Exception as e:
            return jsonify({"t": None, "how": "error", "error": str(e)[:200]}), 500

    @app.get("/api/chat/jump")
    def api_chat_jump():   # 审片 app (Q7): R on the cut page -> raw clip/time; R on the raw page -> cut time, or none
        from .locate import jump
        a = request.args
        target = a.get("preview") or None
        if target and not re.fullmatch(r"preview-\d{8}-\d{6}\.mp4", target):
            target = None
        try:
            if a.get("cut_t") is not None:
                return jsonify(jump(get_project(), cut_t=a.get("cut_t", type=float, default=0.0), preview=target))
            return jsonify(jump(get_project(), clip=a.get("clip", ""), clip_t=a.get("clip_t", type=float, default=0.0),
                                preview=target))
        except Exception as e:
            return jsonify({"t": None, "clip": None, "error": str(e)[:200]}), 500

    @app.post("/api/chat")
    def api_chat_post():
        body = request.get_json(silent=True) or {}
        text, ctx, mode = body.get("text") or "", body.get("ctx") or {}, body.get("mode")
        if not isinstance(text, str) or len(text) > 4000 or not isinstance(ctx, dict):
            return jsonify({"ok": False}), 400
        page = body.get("page")
        if page in ("raw", "cut", "shorts", "final"):
            ctx["page"] = page
        clean_box(ctx)
        if mode == "handoff":   # text optional: hand over whatever is pending
            return jsonify(dict(handoff(get_project(), text, ctx), ok=True))
        if not text.strip():
            return jsonify({"ok": False}), 400
        st = PENDING if mode == "comment" else None   # no mode = an old page: sent at once
        return jsonify({"ok": True, "message": post(get_project(), "creator", text, ctx, st)})


WIDGET = r"""
<style>
/* Chat box. Docks into the page's #chatDock (a sidebar slot) when there is one, else floats bottom-right.
   Colours come from theme.py tokens, so it matches the page around it. */
#cb{display:flex;flex-direction:column;min-height:0;background:var(--surface);color:var(--text);
  font:15px/1.6 var(--font);border:1px solid var(--line);border-radius:var(--r);overflow:hidden}
#cb.float{position:fixed;right:16px;bottom:16px;width:340px;height:420px;max-width:calc(100vw - 32px);z-index:9999;box-shadow:var(--sh-2)}
#cb.docked{height:100%}
/* hide the whole right rail (creator 11/10): button in the chat header, ⌥⌘S (app menu), restore tab on the right edge */
[data-fsroot].norail:not(.fs){grid-template-columns:minmax(0,1fr)!important}
[data-fsroot].norail:not(.fs) [data-fsrail]{display:none!important}
#cbRail{display:none;position:fixed;right:0;top:50%;transform:translateY(-50%);z-index:9998;width:26px;height:64px;padding:0;border:1px solid var(--line);
  border-right:0;border-radius:10px 0 0 10px;background:var(--surface);color:var(--text-2);box-shadow:var(--sh-2);cursor:pointer;place-items:center}
html.norail #cbRail{display:grid}
html.norail:has([data-fsroot].fs) #cbRail{display:none}
#cb:not(.docked) #cbHide{display:none}
#cb.min{height:auto}
#cb.min #cbBody{display:none}
#cbHead{display:flex;align-items:center;gap:8px;padding:9px 8px 9px 12px;cursor:pointer;user-select:none;flex:none;
  border-bottom:1px solid var(--line)}
#cb.min #cbHead{border-bottom-color:transparent}
#cbHead .ic{width:22px;height:22px;border-radius:7px;background:var(--accent-soft);color:var(--accent);display:grid;place-items:center;flex:none}
#cbHead b{font-weight:600;font-size:14px;white-space:nowrap;flex:none}
#cbDot{width:7px;height:7px;border-radius:50%;background:var(--accent);display:none;margin-left:-2px}
#cbHead .sp{flex:1}
#cbStat{display:none;align-items:center;gap:5px;font-size:12px;font-weight:400;color:var(--text-3);padding:1px 8px 1px 7px;border-radius:999px;
  background:var(--surface-3);white-space:nowrap}
#cbStat.known{display:inline-flex}
#cbStat{min-width:0;overflow:hidden;white-space:nowrap}   /* narrow rails (终版, 筛选 beside it): the pill shrinks, the title never wraps */
#cbStat>span{overflow:hidden;text-overflow:ellipsis}
#cbStat i{width:6px;height:6px;border-radius:50%;background:var(--faint);flex:none}
#cbStat.on{background:var(--ok-soft);color:var(--ok)}
#cbStat.on i{background:var(--used);box-shadow:0 0 0 3px rgba(34,197,94,.18)}
#cbHint.off{color:var(--text-2)}
#cbTog,#cbHide{border:0;background:transparent;color:var(--text-3);width:26px;height:26px;padding:0;border-radius:7px;display:grid;place-items:center}
#cbTog:hover{background:var(--surface-3);color:var(--text)}
#cbTog svg{transition:transform .15s}
#cb.min #cbTog svg{transform:rotate(180deg)}
#cbBody{display:flex;flex-direction:column;flex:1;min-height:0}
#cbList{flex:1;min-height:0;overflow-y:auto;padding:10px 12px 4px;background:var(--surface-2)}
#cbEmpty{color:var(--text-3);font-size:12px;text-align:center;padding:18px 8px}
/* 筛选 (creator 12/06: 原片 / 成片 notes mixed in one thread): display only, chat.jsonl untouched */
#cbFilt{height:24px;max-width:118px;flex:none;border:1px solid var(--line-2);border-radius:7px;color:var(--text-2);font-size:12px;
  padding:0 20px 0 8px;cursor:pointer;-webkit-appearance:none;appearance:none;background:var(--surface) url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='10' height='10' viewBox='0 0 16 16' fill='none' stroke='%238a8f98' stroke-width='2' stroke-linecap='round'%3E%3Cpath d='M4 6l4 4 4-4'/%3E%3C/svg%3E") no-repeat right 6px center}
#cbFilt.on{color:var(--accent);border-color:var(--accent-line);background-color:var(--accent-soft)}
#cb.min #cbFilt{display:none}
.cbm.fhide{display:none}
#cbFEmpty{color:var(--text-3);font-size:12px;text-align:center;padding:18px 8px}
.cbm{display:flex;flex-direction:column;margin:0 0 10px;max-width:90%;position:relative}
.cbm .react{align-self:flex-end;margin-top:-8px;margin-right:6px;font-size:13px;line-height:1;padding:3px 6px;border-radius:999px;background:var(--surface);border:1px solid var(--line);box-shadow:var(--sh-1)}
.cbm .bub{padding:7px 11px;border-radius:12px;white-space:pre-wrap;word-break:break-word}
.cbm.creator{margin-left:auto;align-items:flex-end}
.cbm.creator .bub{background:var(--accent-soft);color:#1b3a7a;border-bottom-right-radius:4px}
.cbm.claude .bub,.cbm.codex .bub,.cbm.agent .bub{background:var(--surface);border:1px solid var(--line);border-bottom-left-radius:4px}
.cbm .w{font-size:11px;color:var(--text-3);margin:0 4px 3px;font-variant-numeric:tabular-nums;display:flex;align-items:center;gap:5px;flex-wrap:wrap}
/* 「评论」 drafts wait for 「交给 Agent」: dashed bubble + a calm amber pill; handed-over notes get a small ✓ */
.cbm .w .pend{font-size:10.5px;line-height:16px;padding:0 7px;border-radius:999px;background:var(--q-soft);color:var(--q-ink);white-space:nowrap}
.cbm .w .sent{color:var(--ok);font-size:11px;line-height:1}
.cbm.pending .bub{background:transparent;border:1px dashed var(--accent-line)}
/* the note's time: click = jump to that moment in the current video (mapped onto the newest cut) */
.cbm .w .loc{cursor:pointer;color:var(--accent);text-decoration:underline dotted;text-underline-offset:2px}
.cbm .w .loc:hover{text-decoration-style:solid}
.cbm .w .locnow{color:var(--text-2)}
/* pending notes can still be edited or deleted */
.cbm .w .act{border:0;background:transparent;color:var(--text-3);font:inherit;font-size:11px;padding:0 3px;border-radius:5px;cursor:pointer}
.cbm .w .act:hover{color:var(--text);background:var(--surface-3)}
.cbm .w .act.warn{color:var(--danger)}
.cbm .edbox{display:flex;flex-direction:column;gap:5px;align-items:flex-end;width:100%}
.cbm .edbox textarea{width:100%;min-width:220px;resize:vertical;min-height:54px;border:1px solid var(--accent-line);border-radius:10px;
  padding:6px 9px;font:inherit;line-height:1.45;background:var(--surface);color:var(--text)}
.cbm .edbox .row{display:flex;gap:6px}
.cbm .edbox button{height:26px;padding:0 10px;font-size:12px}
#cbForm{display:flex;flex-direction:column;gap:6px;padding:8px 8px 6px;border-top:1px solid var(--line);flex:none}
#cbIn{width:100%;resize:none;min-height:36px;max-height:110px;border:1px solid var(--line-2);border-radius:var(--r-sm);
  padding:7px 10px;font:inherit;line-height:1.45;background:var(--surface);overflow-y:auto}
#cbRow{display:flex;align-items:center;gap:6px}
/* quick phrases (creator, 2026-10-15): one click puts a phrase he says often into the box; Enter sends */
#cbQuick{display:flex;flex-wrap:wrap;gap:5px}
#cbQuick button{height:24px;padding:0 9px;border-radius:999px;border:1px solid var(--line-2);background:var(--surface-2);
  color:var(--text-2);font:12px/22px var(--font);cursor:pointer;white-space:nowrap}
#cbQuick button:hover{border-color:var(--accent-line);color:var(--accent);background:var(--accent-soft)}
#cbKeys{flex:1;min-width:0;font-size:11px;line-height:1.35;color:var(--text-3)}
#cbKeys b{font-weight:500;color:var(--text-2)}
#cbKeys span{white-space:nowrap}
#cbKeys.flash{color:var(--ok);font-weight:500}
/* 框选 (Q6): the rectangle drawn on the picture */
#cbBox{height:30px;padding:0 10px;flex:none;white-space:nowrap;display:none}
#cbBox.has{display:inline-flex;align-items:center}
#cbBox.on{color:var(--accent);border-color:var(--accent-line);background:var(--accent-soft)}
.cbBoxEl{position:absolute;z-index:6;border:2px solid var(--box);border-radius:3px;pointer-events:none;display:none;
  box-shadow:0 0 0 1px rgba(0,0,0,.5)}
.cbBoxDraw{position:absolute;z-index:7;cursor:crosshair;background:var(--box-veil)}
#cbNote,#cbSend{height:30px;padding:0 12px;flex:none;white-space:nowrap;display:inline-flex;align-items:center;gap:6px}
#cbSend .n{display:none;min-width:18px;height:18px;padding:0 5px;border-radius:999px;background:rgba(255,255,255,.24);
  font:600 11px/18px var(--font);text-align:center;font-variant-numeric:tabular-nums}
#cbSend.has .n{display:inline-block}
#cbHint{font-size:11px;color:var(--text-3);padding:0 12px 7px;flex:none}
#cbHint:empty{display:none}
/* ---- fullscreen: video + chat (see module doc) */
.fsbar,#cbBubble{display:none}
#cbEp{display:none}
[data-fsroot].fs #cbEp{display:block;position:absolute;top:14px;left:16px;z-index:25;padding:5px 12px;border-radius:9px;
  background:rgba(0,0,0,.55);color:#fff;font:600 15px/1.35 var(--font);letter-spacing:.02em;pointer-events:none;
  box-shadow:0 1px 6px rgba(0,0,0,.35)}
[data-fsroot].fs.fs-float #cbEp{left:auto;right:16px}
[data-fsroot].fs{__DARK__}
[data-fsroot].fs{position:fixed;inset:0;z-index:1000;width:100vw;height:100vh;margin:0;padding:0;background:var(--stage);
  display:grid;grid-template-columns:minmax(0,1fr) clamp(320px,22vw,420px);gap:0;overflow:hidden}
[data-fsroot].fs [data-fsrail]{position:relative;top:auto;height:100vh;max-height:none;min-height:0;display:flex;flex-direction:column;gap:10px;
  padding:8px 12px 12px;background:#111418;border-left:1px solid #20252c;color:var(--text)}
[data-fsroot].fs #chatDock{flex:1 1 auto;min-height:160px;height:auto}
[data-fsroot].fs #chatDock.min{flex:none;min-height:0}
[data-fsroot].fs .cbm.creator .bub{color:#dbe7ff}
[data-fsroot].fs .fsbar{display:flex;align-items:center;gap:4px;height:30px;flex:none;color:var(--text-3);font-size:12px;user-select:none}
.fsbar .grip{display:none;width:18px;height:24px;place-items:center;color:var(--text-3);cursor:grab}
.fsbar .fst{white-space:nowrap;overflow:hidden;text-overflow:ellipsis;min-width:0}
.fsbar .sp{flex:1}
.fsbar .fsb{border:0;background:transparent;color:var(--text-2);height:26px;padding:0 8px;font-size:12px;border-radius:7px;
  display:inline-flex;align-items:center;gap:5px;white-space:nowrap}
.fsbar .fsb:hover{background:var(--surface-3);color:var(--text)}
.fsbar .fsb kbd{font:500 10px/14px var(--font);padding:0 4px;margin:0;background:transparent;color:var(--text-3);border:1px solid rgba(255,255,255,.22);border-radius:4px}
.fsbar .fsb[data-a=min]{display:none}
/* float: the video gets the whole screen, the rail becomes a translucent panel */
[data-fsroot].fs.fs-float{grid-template-columns:minmax(0,1fr)}
[data-fsroot].fs.fs-float [data-fsrail]{position:absolute;right:var(--fsr,20px);bottom:var(--fsb,164px);width:var(--fsw,min(350px,calc(100vw - 32px)));
  height:var(--fsh,min(560px,calc(100vh - 200px)));padding:4px 10px 10px;z-index:20;border:1px solid rgba(255,255,255,.12);border-radius:14px;
  background:rgba(16,18,22,.66);-webkit-backdrop-filter:blur(18px) saturate(1.3);backdrop-filter:blur(18px) saturate(1.3);
  box-shadow:0 14px 44px rgba(0,0,0,.5);--surface:rgba(255,255,255,.05);--surface-2:rgba(0,0,0,.18);--line:rgba(255,255,255,.10)}
/* float panel: drag the left edge, top edge or top-left corner to resize */
.fsrz{display:none;position:absolute;z-index:3}
[data-fsroot].fs.fs-float .fsrz{display:block}
.fsrz.l{left:-5px;top:12px;bottom:12px;width:10px;cursor:ew-resize}
.fsrz.t{top:-5px;left:12px;right:12px;height:10px;cursor:ns-resize}
.fsrz.tl{left:-6px;top:-6px;width:16px;height:16px;cursor:nwse-resize}
[data-fsroot].fs.fs-float [data-fsrail] #cbForm textarea{background:rgba(0,0,0,.25)}
[data-fsroot].fs.fs-float #cbList{-webkit-mask-image:linear-gradient(to bottom,transparent,#000 22px);mask-image:linear-gradient(to bottom,transparent,#000 22px)}
[data-fsroot].fs.fs-float .fsbar{cursor:grab}
[data-fsroot].fs.fs-float .fsbar.drag{cursor:grabbing}
[data-fsroot].fs.fs-float .fsbar .grip{display:grid}
[data-fsroot].fs.fs-float .fsbar .fsb[data-a=min]{display:inline-flex}
[data-fsroot].fs.fs-min [data-fsrail]{display:none}
[data-fsroot].fs.fs-min #cbBubble{display:grid;place-items:center;position:absolute;right:var(--fsr,20px);bottom:var(--fsb,164px);z-index:20;
  width:52px;height:52px;padding:0;border-radius:50%;border:1px solid rgba(255,255,255,.16);color:#fff;cursor:pointer;
  background:rgba(16,18,22,.7);-webkit-backdrop-filter:blur(14px);backdrop-filter:blur(14px);box-shadow:0 8px 24px rgba(0,0,0,.45)}
#cbBubble:hover{background:rgba(40,44,52,.85)}
#cbBubble .st{position:absolute;right:3px;bottom:3px;width:12px;height:12px;border-radius:50%;background:#6b7280;border:2px solid #15181c}
#cbBubble.on .st{background:var(--used)}
#cbBubble .badge{position:absolute;top:-4px;right:-4px;min-width:20px;height:20px;padding:0 5px;border-radius:999px;background:var(--accent);
  color:#fff;font:600 11px/20px var(--font);text-align:center;display:none}
#cbBubble.unread .badge{display:block}
#cbBubble.q{border-color:var(--q);box-shadow:0 0 0 3px rgba(245,158,11,.35),0 8px 24px rgba(0,0,0,.45)}
#cbQHint{display:none;position:absolute;top:16px;left:50%;transform:translateX(-50%);z-index:21;background:var(--q-soft);color:var(--q-ink);
  border:1px solid var(--q-line);-webkit-backdrop-filter:blur(10px);backdrop-filter:blur(10px);background:rgba(40,28,4,.82);
  font-size:13px;font-weight:500;padding:5px 14px;border-radius:999px;pointer-events:none;white-space:nowrap}
[data-fsroot].fs.fs-min.fs-q #cbQHint{display:block}
#cbBubble.q::after{content:'?';position:absolute;top:-5px;left:-5px;width:20px;height:20px;border-radius:50%;background:var(--q);color:#1c1300;
  font:700 12px/20px var(--font);text-align:center}
</style>
<section id="cb" aria-label="和 Agent 聊">
 <div id="cbHead" title="收起 / 展开">
  <span class="ic"><svg width="13" height="13" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round"><path d="M2.5 3.5h11v7.5H7l-3 2.5V11H2.5z"/></svg></span>
  <b>和 Agent 聊</b><span id="cbDot"></span><span id="cbStat"><i></i><span></span></span><span class="sp"></span>
  <select id="cbFilt" tabindex="-1" title="只看某一页上写的意见（只影响显示）" aria-label="筛选意见"></select>
  <button id="cbHide" type="button" tabindex="-1" title="隐藏右边栏（⌥⌘S）" aria-label="隐藏右边栏"><svg width="15" height="13" viewBox="0 0 18 14" fill="none" stroke="currentColor" stroke-width="1.5"><rect x=".75" y=".75" width="16.5" height="12.5" rx="2.6"/><path d="M11.8 1v12"/></svg></button>
  <button id="cbTog" type="button" tabindex="-1" aria-label="收起/展开"><svg width="14" height="14" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M4 6l4 4 4-4"/></svg></button>
 </div>
 <div id="cbBody"><div id="cbList" class="scroll"><div id="cbEmpty">还没有消息。边看边写意见，Agent 会在这里回复。</div></div>
  <form id="cbForm"><div id="cbQuick"></div><textarea id="cbIn" rows="1" placeholder="边看边写意见…（自动带上当前位置）"></textarea>
   <div id="cbRow"><span id="cbKeys"></span>
    <button id="cbBox" type="button" title="在画面上拖一个框，跟下一条评论一起存（Esc 取消）">框选</button>
    <button id="cbNote" type="button" title="先存着，不叫 Agent（Shift+回车）">评论</button>
    <button id="cbSend" type="submit" class="pri" title="连同待交的评论一起交给 Agent">交给 Agent<span class="n"></span></button></div></form>
  <div id="cbHint"></div></div>
</section>
<button id="cbRail" type="button" title="显示右边栏（⌥⌘S）" aria-label="显示右边栏"><svg width="12" height="12" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M10 3L5 8l5 5"/></svg></button>
<script>
(function(){
  const PAGE='__CHAT_PAGE__', box=document.getElementById('cb'), list=document.getElementById('cbList'),
        inp=document.getElementById('cbIn'), dot=document.getElementById('cbDot'), dock=document.getElementById('chatDock');
  if(dock){dock.appendChild(box);box.classList.add('docked')}else box.classList.add('float');
  const FS=fullscreenChat();
  let last=0, pinned=true;   // keep the thread scrolled to the newest message unless he scrolled up
  let userAt=0;               // only his own scrolling unpins (layout changes also fire scroll events)
  ['wheel','pointerdown','touchstart','keydown'].forEach(ev=>list.addEventListener(ev,()=>{userAt=Date.now()},{passive:true}));
  list.addEventListener('scroll',()=>{if(Date.now()-userAt<1500)pinned=list.scrollHeight-list.scrollTop-list.clientHeight<24},{passive:true});
  new ResizeObserver(()=>{if(pinned)list.scrollTop=list.scrollHeight}).observe(list);
  const setMin=m=>{box.classList.toggle('min',m);if(dock)dock.classList.toggle('min',m);if(!m){dot.style.display='none';list.scrollTop=list.scrollHeight}};
  try{if(localStorage.getItem('cb_min')==='1')setMin(true)}catch(e){}
  const root=document.querySelector('[data-fsroot]');
  const setRail=on=>{if(!root)return;root.classList.toggle('norail',!on);document.documentElement.classList.toggle('norail',!on);try{localStorage.setItem('cb_norail',on?'0':'1')}catch(e){}};
  const toggleRail=()=>setRail(!!root&&root.classList.contains('norail'));
  try{if(localStorage.getItem('cb_norail')==='1')setRail(false)}catch(e){}
  document.getElementById('cbHide').onclick=e=>{e.stopPropagation();setRail(false)};
  document.getElementById('cbRail').onclick=()=>setRail(true);
  document.addEventListener('keydown',e=>{if(e.metaKey&&e.altKey&&e.code==='KeyS'){e.preventDefault();toggleRail()}});
  window.addEventListener('message',e=>{if(e.data&&e.data.shenpian==='rail')toggleRail()});   // 审片.app menu 显示 → 右边栏
  document.getElementById('cbHead').onclick=()=>{setMin(!box.classList.contains('min'));
    try{localStorage.setItem('cb_min',box.classList.contains('min')?'1':'0')}catch(e){}};
  const where0=c=>!c?'':c.short?`Short ${c.short} @ ${(+c.short_t||0).toFixed(1)}s`:c.final_t!=null?`终版 ${Math.floor(c.final_t/60)}:${(c.final_t%60).toFixed(1).padStart(4,'0')}`:c.clip?`原片 ${c.clip} @ ${(+c.clip_t||0).toFixed(1)}s`:(c.cut_t!=null?`成片 ${Math.floor(c.cut_t/60)}:${(c.cut_t%60).toFixed(1).padStart(4,'0')}`:'');
  const where=c=>{const w=where0(c);return w&&c.box?w+' ▭':w};
  // 筛选: 全部 / 原片 / 成片 / 终版 (+ Shorts when there are any) by each note's ctx.page; an agent reply goes with
  // the note it answers (the last note before it). Display only. The choice is kept by the app shell (every page
  // has its own port, so localStorage alone would forget it per tab / episode); a plain browser keeps it locally.
  const FILT=(function(){const sel=document.getElementById('cbFilt'),inApp=window.top!==window;
    const NAMES={raw:'原片',cut:'成片',final:'终版',shorts:'Shorts'};let f='all',lastCat='';
    try{f=localStorage.getItem('cb_filter')||'all'}catch(e){}
    function cat(m){const c=m.ctx||{};let k=c.page;
      if(!NAMES[k])k=c.short?'shorts':c.final_t!=null?'final':c.clip?'raw':c.cut_t!=null?'cut':'';
      if(m.role==='creator'){if(k)lastCat=k;return k||'all'}
      return k||lastCat||'all'}
    function place(d){d.classList.toggle('fhide',f!=='all'&&d.dataset.cat!=='all'&&d.dataset.cat!==f)}
    function refresh(){const n={raw:0,cut:0,final:0,shorts:0};let all=0;
      list.querySelectorAll('.cbm[data-note]').forEach(d=>{all++;if(n[d.dataset.cat]!=null)n[d.dataset.cat]++});
      const keys=['raw','cut','final'].concat(n.shorts||f==='shorts'?['shorts']:[]);
      sel.innerHTML=`<option value="all">全部 ${all}</option>`+keys.map(k=>`<option value="${k}">${NAMES[k]} ${n[k]}</option>`).join('');
      sel.value=f;sel.classList.toggle('on',f!=='all');
      list.querySelectorAll('.cbm').forEach(place);
      let e=document.getElementById('cbFEmpty');const any=list.querySelector('.cbm:not(.fhide)');
      if(f!=='all'&&!any&&all){if(!e){e=document.createElement('div');e.id='cbFEmpty';list.appendChild(e)}
        e.textContent=`没有在「${NAMES[f]}」上写的意见。右上角选「全部」看所有。`}else if(e)e.remove()}
    function set(v,tell){if(v!=='all'&&!NAMES[v])v='all';if(v===f&&!tell){return}f=v;
      try{localStorage.setItem('cb_filter',v)}catch(e){}
      if(tell&&inApp)parent.postMessage({shenpian:'chatFilter',v},'*');
      refresh();list.scrollTop=list.scrollHeight}
    ['click','mousedown','dblclick'].forEach(ev=>sel.addEventListener(ev,e=>e.stopPropagation()));   // the header click folds the box
    sel.addEventListener('keydown',e=>e.stopPropagation());
    sel.onchange=()=>{set(sel.value,true);sel.blur()};
    window.addEventListener('message',e=>{const d=e.data;if(d&&d.shenpian==='chatFilter'&&e.source===parent)set(d.v,false)});
    if(inApp)parent.postMessage({shenpian:'chatFilterGet'},'*');
    refresh();
    return {cat,place,refresh,set}})();
  function add(m){const e=document.getElementById('cbEmpty');if(e)e.remove();
    if(m.react_to){const t=list.querySelector('[data-mid="'+m.react_to+'"]');
      if(t){let r=t.querySelector('.react');if(!r){r=document.createElement('span');r.className='react';t.appendChild(r)}r.textContent=m.text}return}
    const d=document.createElement('div');d.className='cbm '+m.role;d.dataset.mid=m.id;
    d.dataset.cat=FILT.cat(m);if(m.role==='creator')d.dataset.note='1';FILT.place(d);
    const w=document.createElement('span');w.className='w';
    const fromAgent=m.role==='claude'||m.role==='codex'||m.role==='agent';
    const sender=({claude:'Claude Code',codex:'Codex',agent:'Agent'})[m.role]||'我';
    const wt=document.createElement('span');wt.textContent=(m.id?'#'+m.id+' · ':'')+sender+' · '+String(m.ts||'').slice(11,16)+(m.ctx&&where(m.ctx)?' · ':'');w.appendChild(wt);
    if(m.ctx&&where(m.ctx)){const lc=document.createElement('span');lc.textContent=where(m.ctx);
      if(window.chatSeek&&m.role==='creator'){lc.className='loc';lc.title='点一下：跳到当前视频里的这个位置（剪辑改过也会对上）';
        lc.onclick=async e=>{e.stopPropagation();const r=await window.chatSeek(m);
          let n=w.querySelector('.locnow');if(!n){n=document.createElement('span');n.className='locnow';lc.after(n)}
          n.textContent=r&&r.label?'→ '+r.label:'→ 找不到了';
          if(r&&m.ctx.box)setTimeout(()=>BOX.show(m.ctx.box,5000),350)}}
      w.appendChild(lc)}
    const b=document.createElement('div');b.className='bub';b.textContent=m.text;
    d.appendChild(w);d.appendChild(b);list.appendChild(d);
    if(m.role==='creator'){if(m.status==='pending'){d.classList.add('pending');const p=document.createElement('span');p.className='pend';p.textContent='待交给 Agent';w.appendChild(p);pend.add(m.id);addActs(d,m)}
      else markSent(d)}   // no status (older messages) = sent
    if(pinned||m.role==='creator')list.scrollTop=list.scrollHeight;
    if(fromAgent&&box.classList.contains('min'))dot.style.display='inline-block';
    if(fromAgent&&loaded&&FS.hidden())FS.unread()}
  let loaded=false;   // the first poll is history, not news
  const pend=new Set(), sendBtn=document.getElementById('cbSend');
  // pending 评论: 编辑 / 删除 until handed over (the agent never saw them)
  async function editReq(id,body){try{const r=await fetch('/api/chat/edit',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify(Object.assign({id},body))});return (await r.json()).ok}catch(e){return false}}
  function dropMsg(id){pend.delete(id);const d=list.querySelector('.cbm.creator[data-mid="'+id+'"]');if(d)d.remove();count();FILT.refresh()}
  function addActs(d,m){const w=d.querySelector('.w'),eb=document.createElement('button'),db=document.createElement('button');
    eb.className='act';eb.textContent='编辑';db.className='act';db.textContent='删除';eb.type=db.type='button';
    eb.onclick=e=>{e.stopPropagation();if(d.querySelector('.edbox'))return;const b=d.querySelector('.bub');
      const box=document.createElement('div');box.className='edbox';const ta=document.createElement('textarea');ta.value=b.textContent;
      const row=document.createElement('div');row.className='row';const ok=document.createElement('button');ok.textContent='保存';ok.className='primary';
      const no=document.createElement('button');no.textContent='取消';row.append(no,ok);box.append(ta,row);b.style.display='none';b.after(box);ta.focus();
      const close=()=>{box.remove();b.style.display=''};no.onclick=close;
      const save=async()=>{const t=ta.value.trim();if(!t){close();return}
        if(await editReq(m.id,{text:t})){b.textContent=t;close();flash('已改')}else{close();flash('改不了：已经交给 Agent 了')}};
      ok.onclick=save;ta.onkeydown=ev=>{ev.stopPropagation();if(ev.key==='Enter'&&!ev.shiftKey&&!ev.altKey){ev.preventDefault();save()}else if(ev.key==='Escape')close()}};
    let armed=0;db.onclick=async e=>{e.stopPropagation();
      if(Date.now()-armed>3000){armed=Date.now();db.textContent='确认删除？';db.classList.add('warn');
        setTimeout(()=>{if(Date.now()-armed>=3000){db.textContent='删除';db.classList.remove('warn')}},3100);return}
      if(await editReq(m.id,{delete:true})){dropMsg(m.id);flash('已删除')}else flash('删不了：已经交给 Agent 了')};
    w.append(eb,db)}
  function markSent(d){d.classList.remove('pending');const p=d.querySelector('.w .pend');if(p)p.remove();d.querySelectorAll('.w .act,.edbox').forEach(x=>x.remove());
    const bb=d.querySelector('.bub');if(bb)bb.style.display='';
    if(!d.querySelector('.w .sent')){const s=document.createElement('span');s.className='sent';s.textContent='✓';s.title='已交给 Agent';d.querySelector('.w').appendChild(s)}}
  function setSent(id){pend.delete(id);const d=list.querySelector('.cbm.creator[data-mid="'+id+'"]');if(d)markSent(d)}
  function count(){const n=pend.size;sendBtn.classList.toggle('has',n>0);sendBtn.querySelector('.n').textContent=n;
    sendBtn.title=n?`连同 ${n} 条待交的评论一起交给 Agent（回车）`:`交给 Agent（回车）`}
  async function poll(){try{const r=await fetch('/api/chat?after='+last);const ms=await r.json();
    const n0=last;ms.forEach(m=>{if(m.id>last){add(m);last=m.id}});if(last!==n0||!loaded)FILT.refresh();count();loaded=true}catch(e){}}
  // is the agent listening? (a `chat watch` heartbeat younger than 8 s)
  const st=document.getElementById('cbStat'), hint=document.getElementById('cbHint'),
        OFF='Agent 没在听 · 消息会保留，开了以后会看';
  let flashT=0;
  function showStatus(on){FS.listening(on);st.classList.add('known');st.classList.toggle('on',on);
    st.lastChild.textContent=on?'Agent 在听':'Agent 没在听';st.title=on?'Agent 在听，交给它的消息马上会看到':OFF;
    hint.textContent=on?'':OFF;hint.classList.toggle('off',!on)}
  async function status(){try{const j=await (await fetch('/api/chat/status',{cache:'no-store'})).json();showStatus(!!j.listening);
    const del=new Set(j.deleted||[]);[...pend].forEach(id=>{if(del.has(id))dropMsg(id)});   // deleted on the other page
    if(j.texts)Object.entries(j.texts).forEach(([id,t])=>{const d=list.querySelector('.cbm.creator[data-mid="'+id+'"]');   // edited there
      if(d&&!d.querySelector('.edbox')){const b=d.querySelector('.bub');if(b&&b.textContent!==t)b.textContent=t}});
    if(Array.isArray(j.pending)){const sp=new Set(j.pending);[...pend].forEach(id=>{if(!sp.has(id))setSent(id)});count()}}catch(e){}}  // handed over elsewhere (the other page)
  const MOD=/Mac|iPhone|iPad/.test(navigator.platform)?'⌘':'Ctrl+', keys=document.getElementById('cbKeys'),
        KEYS=`<span><b>回车</b> 交给 Agent ·</span> <span><b>Shift+回车</b> 评论</span>`;
  function flash(t){keys.textContent=t;keys.classList.add('flash');const my=flashT=Date.now();   // the confirmation sits where the key hint was
    setTimeout(()=>{if(flashT===my){keys.innerHTML=KEYS;keys.classList.remove('flash')}},3500)}
  keys.innerHTML=KEYS;
  keys.title='评论：先存着，不叫 Agent；交给 Agent：连同所有待交的评论一起交过去。Option+回车换行，自动带上当前视频位置。';
  const grow=()=>{inp.style.height='auto';inp.style.height=Math.min(110,inp.scrollHeight+2)+'px'};
  // quick phrases: click = put it in the box (appended if something is typed), caret at the end, Enter sends
  const QUICK=__QUICK__;
  const qb=document.getElementById('cbQuick');
  QUICK.forEach(t=>{const b=document.createElement('button');b.type='button';b.textContent=t;b.title='放进输入框（回车发出）';
    b.onmousedown=e=>e.preventDefault();   // keep the video's focus/selection logic out of it
    b.onclick=e=>{e.stopPropagation();const v=inp.value.trim();inp.value=v?(v+(/[，。！？,.!?]$/.test(v)?'':'，')+t):t;grow();inp.focus();
      inp.setSelectionRange(inp.value.length,inp.value.length)};qb.appendChild(b)});
  // 框选 (Q6): drag a rectangle on the picture; it rides along with the next note as ctx.box (0-1 of the frame)
  const BOX=(function(){const btn=document.getElementById('cbBox');let pend=null,hideT=0,cancel=null;
    const vid=()=>{try{return window.chatVideo&&window.chatVideo()}catch(e){return null}};
    btn.classList.toggle('has',!!window.chatVideo);
    function frame(v){const P=v.parentElement.getBoundingClientRect(),R=v.getBoundingClientRect(),vw=v.videoWidth||16,vh=v.videoHeight||9,
      k=Math.min(R.width/vw,R.height/vh),w=vw*k,h=vh*k;return {x:R.left-P.left+(R.width-w)/2,y:R.top-P.top+(R.height-h)/2,w,h}}
    function el(v){let e=v.parentElement.querySelector(':scope>.cbBoxEl');if(!e){e=document.createElement('div');e.className='cbBoxEl';v.parentElement.appendChild(e)}return e}
    function draw(v,b){const f=frame(v),e=el(v);Object.assign(e.style,{left:f.x+b[0]*f.w+'px',top:f.y+b[1]*f.h+'px',width:b[2]*f.w+'px',height:b[3]*f.h+'px',display:'block'})}
    function hide(){document.querySelectorAll('.cbBoxEl').forEach(e=>e.style.display='none')}
    function mark(){btn.classList.toggle('on',!!pend||!!cancel);btn.textContent=pend?'已框选 ✕':cancel?'取消框选':'框选'}
    // one veil at a time: a second click while drawing cancels (each click used to stack another veil, 12/06 「越来越黑」)
    function start(){const v=vid();if(!v||!v.videoWidth){flash('没有画面可以框');return}
      document.querySelectorAll('.cbBoxDraw').forEach(e=>e.remove());
      v.pause();hide();const f=frame(v),ov=document.createElement('div');ov.className='cbBoxDraw';
      Object.assign(ov.style,{left:f.x+'px',top:f.y+'px',width:f.w+'px',height:f.h+'px'});v.parentElement.appendChild(ov);flash('在画面上拖一个框');
      let p0=null;const at=e=>{const r=ov.getBoundingClientRect();return [Math.max(0,Math.min(1,(e.clientX-r.left)/r.width)),Math.max(0,Math.min(1,(e.clientY-r.top)/r.height))]};
      const rect=(a,b)=>[Math.min(a[0],b[0]),Math.min(a[1],b[1]),Math.abs(a[0]-b[0]),Math.abs(a[1]-b[1])];
      const esc=e=>{if(e.key==='Escape'){e.preventDefault();e.stopPropagation();done(null)}};
      const done=b=>{ov.remove();cancel=null;document.removeEventListener('keydown',esc,true);
        if(b&&b[2]>0.01&&b[3]>0.01){pend=b.map(x=>Math.round(x*10000)/10000);draw(v,pend);inp.focus();flash('框好了 · 写评论发出去')}else{pend=null;hide()}mark()};
      cancel=()=>done(null);mark();document.addEventListener('keydown',esc,true);
      ['click','dblclick','mousedown'].forEach(ev=>ov.addEventListener(ev,e=>e.stopPropagation()));
      ov.addEventListener('pointerdown',e=>{e.preventDefault();e.stopPropagation();p0=at(e);ov.setPointerCapture(e.pointerId)});
      ov.addEventListener('pointermove',e=>{if(p0)draw(v,rect(p0,at(e)))});
      ov.addEventListener('pointerup',e=>{if(p0)done(rect(p0,at(e)))})}
    btn.addEventListener('mousedown',e=>e.preventDefault());
    btn.onclick=e=>{e.stopPropagation();if(cancel)cancel();else if(pend){pend=null;hide();mark()}else start()};
    return {take:()=>pend,clear(){pend=null;hide();mark()},
      show(b,ms){const v=vid();if(!v)return;const go=()=>{draw(v,b);clearTimeout(hideT);hideT=setTimeout(()=>{if(!pend)hide()},ms||5000)};
        v.videoWidth?go():v.addEventListener('loadedmetadata',go,{once:true})}}})();
  const ctxNow=()=>{let c={};try{c=(window.chatCtx&&window.chatCtx())||{}}catch(e){}const b=BOX.take();if(b)c.box=b;return c};
  let busy=false;
  async function postChat(mode){if(busy)return;const t=inp.value.trim();
    if(mode==='comment'&&!t)return;
    if(mode==='handoff'&&!t&&!pend.size){flash('没有待交的评论');return}
    busy=true;inp.value='';grow();
    try{const r=await fetch('/api/chat',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({text:t,ctx:ctxNow(),page:PAGE,mode})});
      const j=await r.json();if(!r.ok||!j.ok)throw 0;
      if(mode==='handoff'){(j.ids||[]).forEach(setSent);flash(`已交给 Agent（${j.count} 条）`)}
      if(t)BOX.clear();
    }catch(e){if(!inp.value)inp.value=t;grow();flash('没发出去，再试一次')}
    busy=false;await poll()}
  document.getElementById('cbForm').onsubmit=e=>{e.preventDefault();postChat('handoff')};
  document.getElementById('cbNote').onclick=()=>postChat('comment');
  [sendBtn,document.getElementById('cbNote')].forEach(b=>b.addEventListener('mousedown',e=>e.preventDefault()));  // keep focus in the box, so Space never re-presses a button
  inp.addEventListener('input',grow);
  inp.addEventListener('keydown',e=>{e.stopPropagation();
    if(e.key==='Enter'&&!e.isComposing&&e.keyCode!==229){
      if(e.altKey)return;  // Option+Enter: newline
      e.preventDefault();postChat(e.shiftKey?'comment':'handoff')}
    else if(e.key==='Escape')inp.blur()});
  inp.addEventListener('keyup',e=>e.stopPropagation());
  count();poll();status();setInterval(()=>{poll();status()},2000);

  function fullscreenChat(){
    const root=document.querySelector('[data-fsroot]'), rail=root&&root.querySelector('[data-fsrail]');
    const noop={hidden:()=>false,unread(){},listening(){}};
    window.cbFs={toggle(){},sim(){},active:()=>false};
    if(!root||!rail)return noop;
    const ls=(k,v)=>{try{if(v===undefined)return localStorage.getItem(k);localStorage.setItem(k,v)}catch(e){return null}};
    const S={on:false,mode:ls('cb_fs_mode')==='float'?'float':'rail',min:ls('cb_fs_min')==='1',n:0,pos:null};
    try{S.pos=JSON.parse(ls('cb_fs_pos')||'null')}catch(e){}
    const bar=document.createElement('div');bar.className='fsbar';
    bar.innerHTML='<span class="grip" title="拖动"><svg width="10" height="14" viewBox="0 0 10 14" fill="currentColor"><circle cx="2.5" cy="2.5" r="1.3"/><circle cx="7.5" cy="2.5" r="1.3"/><circle cx="2.5" cy="7" r="1.3"/><circle cx="7.5" cy="7" r="1.3"/><circle cx="2.5" cy="11.5" r="1.3"/><circle cx="7.5" cy="11.5" r="1.3"/></svg></span>'
      +'<span class="fst">全屏</span><span class="sp"></span>'
      +'<button type="button" class="fsb" data-a="mode"></button>'
      +'<button type="button" class="fsb" data-a="min" title="收成小气泡">收起</button>';
    rail.prepend(bar);
    const bub=document.createElement('button');bub.type='button';bub.id='cbBubble';bub.title='展开聊天（C）';
    bub.innerHTML='<svg width="22" height="22" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linejoin="round"><path d="M2.5 3.5h11v7.5H7l-3 2.5V11H2.5z"/></svg><i class="st"></i><b class="badge"></b>';
    root.appendChild(bub);
    const ep=document.createElement('div');ep.id='cbEp';root.appendChild(ep);
    const kindLabel=({raw:'原片',shorts:'Shorts',final:'终版'})['__CHAT_PAGE__']||'成片';
    fetch('/api/chat/project').then(r=>r.json()).then(j=>{
      const n=(j&&j.name)||'';ep.textContent=n+' · '+kindLabel;
      const num=(n.match(/^\d+/)||[''])[0];
      if(num&&!document.title.startsWith(num))document.title=num+' '+kindLabel+' · '+document.title;
      root.dataset.ep=n}).catch(()=>{});
    const qh=document.createElement('div');qh.id='cbQHint';qh.textContent='有个问题想问你 · 点右下角的气泡回答';root.appendChild(qh);
    const modeBtn=bar.querySelector('[data-a=mode]');
    function place(){   // keep the floating panel / bubble inside the screen
      if(!S.pos){root.style.removeProperty('--fsr');root.style.removeProperty('--fsb');return}
      const W=root.clientWidth||innerWidth,H=root.clientHeight||innerHeight,w=S.min?52:rail.offsetWidth||360,h=S.min?52:rail.offsetHeight||540;
      const r=Math.max(8,Math.min(W-w-8,S.pos.r)),b=Math.max(8,Math.min(H-h-8,S.pos.b));
      root.style.setProperty('--fsr',r+'px');root.style.setProperty('--fsb',b+'px')}
    function apply(){
      const fl=S.on&&S.mode==='float';
      root.classList.toggle('fs',S.on);root.classList.toggle('fs-rail',S.on&&!fl);root.classList.toggle('fs-float',fl);
      root.classList.toggle('fs-min',fl&&S.min);
      modeBtn.innerHTML=(S.mode==='float'?'放到右边':'悬浮')+' <kbd>C</kbd>';
      modeBtn.title=S.mode==='float'?'聊天放回右边一栏（C）':'视频铺满，聊天悬浮在画面上（C）';
      bar.querySelector('.fst').textContent=fl?'':((root.dataset.ep?root.dataset.ep.split(' - ')[0]+' '+kindLabel+' · ':'')+'全屏 · 聊天');
      if(fl)requestAnimationFrame(place);
      if(!(fl&&S.min)){S.n=0;bub.classList.remove('unread')}
      window.dispatchEvent(new CustomEvent('cbfs',{detail:{on:S.on,mode:S.mode,min:S.min}}))}
    function setMode(m){S.mode=m;ls('cb_fs_mode',m);if(m==='rail'){S.min=false;ls('cb_fs_min','0')}apply()}
    function setMinF(m){S.min=m;ls('cb_fs_min',m?'1':'0');apply()}
    // Inside 审片.app, element fullscreen in WKWebView goes black (creator 11/11): the app makes the whole window
    // fullscreen and hides its own chrome instead, and the page fills its frame (the same look as real fullscreen).
    const inApp=window.top!==window;
    function appFs(on){S.on=on;apply();try{window.parent.postMessage({shenpian:'fs',on},'*')}catch(e){}}
    window.addEventListener('message',e=>{if(e.data&&e.data.shenpian==='fsoff'&&S.on&&inApp){S.on=false;apply()}});
    document.addEventListener('keydown',e=>{if(e.key==='Escape'&&S.on&&inApp&&!document.fullscreenElement){e.preventDefault();appFs(false)}});
    function toggle(){
      if(document.fullscreenElement){document.exitFullscreen().catch(()=>{});return}
      if(inApp){appFs(!S.on);return}
      if(S.on){S.on=false;apply();return}   // simulated
      const rq=root.requestFullscreen||root.webkitRequestFullscreen;if(rq)Promise.resolve(rq.call(root)).catch(()=>{})}
    document.addEventListener('fullscreenchange',()=>{S.on=document.fullscreenElement===root;apply()});
    bar.addEventListener('click',e=>{const b=e.target.closest('.fsb');if(!b)return;const a=b.dataset.a;
      if(a==='mode')setMode(S.mode==='float'?'rail':'float');else if(a==='min')setMinF(true)});
    bub.onclick=()=>setMinF(false);
    // drag the floating panel by its top bar
    let drag=null;
    bar.addEventListener('pointerdown',e=>{if(!(S.on&&S.mode==='float')||e.target.closest('.fsb'))return;
      const rr=root.getBoundingClientRect(),pr=rail.getBoundingClientRect();
      drag={x:e.clientX,y:e.clientY,r:rr.right-pr.right,b:rr.bottom-pr.bottom};bar.setPointerCapture(e.pointerId);bar.classList.add('drag');e.preventDefault()});
    bar.addEventListener('pointermove',e=>{if(!drag)return;S.pos={r:drag.r-(e.clientX-drag.x),b:drag.b-(e.clientY-drag.y)};place()});
    const end=()=>{if(!drag)return;drag=null;bar.classList.remove('drag');ls('cb_fs_pos',JSON.stringify(S.pos))};
    bar.addEventListener('pointerup',end);bar.addEventListener('pointercancel',end);
    window.addEventListener('resize',()=>{if(S.on&&S.mode==='float')place()});
    // resize the floating panel: it is anchored bottom-right, so dragging the left/top edges grows it
    let rz=null;
    try{const z=JSON.parse(ls('cb_fs_size')||'null');if(z){root.style.setProperty('--fsw',z.w+'px');root.style.setProperty('--fsh',z.h+'px')}}catch(e){}
    ['l','t','tl'].forEach(d=>{const h=document.createElement('div');h.className='fsrz '+d;rail.appendChild(h);
      h.addEventListener('pointerdown',e=>{if(!(S.on&&S.mode==='float'))return;rz={d,x:e.clientX,y:e.clientY,w:rail.offsetWidth,h:rail.offsetHeight};
        h.setPointerCapture(e.pointerId);e.preventDefault();e.stopPropagation()});
      h.addEventListener('pointermove',e=>{if(!rz)return;const W=root.clientWidth,H=root.clientHeight;
        if(rz.d!=='t')root.style.setProperty('--fsw',Math.max(260,Math.min(W*0.7,rz.w-(e.clientX-rz.x)))+'px');
        if(rz.d!=='l')root.style.setProperty('--fsh',Math.max(220,Math.min(H-40,rz.h-(e.clientY-rz.y)))+'px')});
      const done=()=>{if(!rz)return;rz=null;ls('cb_fs_size',JSON.stringify({w:rail.offsetWidth,h:rail.offsetHeight}));place()};
      h.addEventListener('pointerup',done);h.addEventListener('pointercancel',done)});
    // C: rail <-> float (only in fullscreen, never while typing)
    document.addEventListener('keydown',e=>{
      if(!S.on||e.metaKey||e.ctrlKey||e.altKey||(e.key!=='c'&&e.key!=='C'))return;
      const t=e.target;if(t&&(/INPUT|SELECT|TEXTAREA/.test(t.tagName)||t.isContentEditable))return;
      e.preventDefault();e.stopPropagation();
      if(S.mode==='float'&&S.min)setMinF(false);else setMode(S.mode==='float'?'rail':'float')},true);
    // a question popping up while the chat is folded: mark the bubble
    setInterval(()=>{const q=!!rail.querySelector('.qa-card:not([hidden])');bub.classList.toggle('q',q);root.classList.toggle('fs-q',q)},400);
    window.cbFs={toggle,active:()=>S.on,sim(on){S.on=!!on;apply()},mode:m=>m?setMode(m):S.mode,fold:setMinF};
    apply();
    return {hidden:()=>S.on&&S.mode==='float'&&S.min,
      unread(){S.n++;const b=bub.querySelector('.badge');b.textContent=S.n>9?'9+':S.n;bub.classList.add('unread')},
      listening(on){bub.classList.toggle('on',on);bub.title=(on?'Agent 在听':'Agent 没在听')+' · 展开聊天（C）'}};
  }
})();
</script>
"""


# Phrases he types again and again in review (edit freely; the first one is his own, 2026-10-15).
QUICK_PHRASES = ["这个clip可以留着", "这段可以多留一点", "这段可以删掉", "字幕改成：", "这里可以加一点讲解"]


def inject(page, kind):
    """kind: 'raw' (footage page), 'cut' (review page), 'shorts' or 'final' (the 终版 tab, final_page.py)."""
    w = WIDGET.replace("__CHAT_PAGE__", kind).replace("__DARK__", theme.DARK).replace("__QUICK__", json.dumps(QUICK_PHRASES, ensure_ascii=False))
    return page.replace("</body>", w + "</body>", 1)


def _line(m):
    return f"#{m['id']} {_where(m.get('ctx'))}{m['text']}".replace("\n", " ⏎ ")


def announce(ms, seen):
    """Watcher output for creator messages that are handed over (sent) and not in `seen` (updated in place).
    A batch of several notes is one line; pending notes print nothing."""
    out, batches = [], {}
    for m in ms:
        if m.get("role") != "creator" or status(m) != SENT or m["id"] in seen:
            continue
        seen.add(m["id"])
        if isinstance(m.get("batch"), int):
            batches.setdefault(m["batch"], []).append(m)
        else:
            out.append((m["id"], f"CHAT {_line(m)}"))
    for b, g in batches.items():
        if len(g) == 1:
            out.append((g[0]["id"], f"CHAT {_line(g[0])}"))
        else:
            out.append((max(m["id"] for m in g), f"CHAT BATCH b{b} ({len(g)} 条): " + " ‖ ".join(_line(m) for m in g)))
    return [line for _, line in sorted(out)]


def watch(project):
    """Stream handed-over creator messages; keep the heartbeat fresh while running, remove it on exit."""
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))   # run the finally on kill / Monitor stop
    signal.signal(signal.SIGHUP, lambda *_: sys.exit(0))
    since = time.time()
    seen = set()
    # Notes handed over while no watcher ran must still be announced (a restart once skipped three of them).
    # The last announced id is kept next to chat.jsonl; with no record yet, history is not news.
    mark = path(project) + ".announced"
    try:
        last = int(open(mark).read().strip() or 0)
    except (OSError, ValueError):
        last = None
    ms = load(project)
    if last is None:   # first watch for this project: history is not news, except notes handed over in the last hour
        recent = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(time.time() - 3600))
        announce([m for m in ms if (m.get("sent_ts") or m.get("ts", "")) < recent], seen)
    else:
        seen.update(m["id"] for m in ms if m["id"] <= last)
    try:
        while True:
            beat(project, since)
            ms = load(project)
            for line in announce(ms, seen):
                print(line, flush=True)
            top = max([m["id"] for m in ms if m["id"] in seen] or [0])
            if top != last:
                with open(mark + ".tmp", "w") as f:
                    f.write(str(top))
                os.replace(mark + ".tmp", mark)
                last = top
            time.sleep(2)
    except KeyboardInterrupt:
        pass
    finally:
        try:
            os.remove(heartbeat_path(project))
        except OSError:
            pass


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    project, cmd = sys.argv[1], sys.argv[2]
    if cmd == "reply":
        print(post(project, agent_role(), " ".join(sys.argv[3:])))
    elif cmd == "react":  # react <id> [emoji]: a small badge on the creator's message, e.g. 👍 = received
        mid = int(sys.argv[3]); emoji = sys.argv[4] if len(sys.argv) > 4 else "👍"
        m = post(project, agent_role(), emoji)
        _set_react(project, m["id"], mid)
        print(m)
    elif cmd == "tail":
        n = int(sys.argv[3]) if len(sys.argv) > 3 else 20
        for m in visible(load(project))[-n:]:
            tag = "[待交] " if m["role"] == "creator" and status(m) == PENDING else (f"[b{m['batch']}] " if m.get("batch") else "")
            print(f"#{m['id']} {m['role']} {m['ts']} {tag}{_where(m.get('ctx'))}{m['text']}")
    elif cmd == "watch":
        watch(project)
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
