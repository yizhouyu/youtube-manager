# 审片.app

A small local Mac app for reviewing an episode: open it, click an episode, review. It replaces opening the
review pages in Chrome. For the human only: nothing in it uploads anything or calls an agent.

## Build / install

    app/build.sh            # -> app/build/审片.app (unsigned, local only)
    app/build.sh --install  # also copies it to ~/Applications/审片.app (keep it in the Dock)

Needs the Command Line Tools (`swiftc`, `sips`, `iconutil`) and the repo venv (Pillow, for the icon).
The app runs the Python code of `~/Desktop/youtube-manager` with its venv (`SHENPIAN_REPO=<repo>` at build or
launch time points it elsewhere, e.g. a worktree).

## How it works

- `main.swift` + `Theme.swift`: one window (native sidebar vibrancy, 52 pt toolbar with the traffic lights),
  a WKWebView, ⌘1–⌘6 in the 显示 menu, and the 「打开其他文件夹…」 folder picker. It starts
  `python -m src.editor.app_server` and stops it on quit.
- `src/editor/app_server.py`: the shell page (episode list + tabs) and everything behind it. Opening an episode
  starts its `footage_player` (and `review_server` when there is an `edl.json`) on free ports 9100–9399; the
  previous episode's servers are stopped (only ones the app started). Logs: `~/Library/Logs/审片/`.
- Look: option B of `DESIGN.md`; tokens in `src/editor/theme.py` (swap `TOKENS`/`DARK_TOKENS`/`FLAVOR` for A/C/D).

Testing without disturbing the person at this Mac: `SHENPIAN_BACKGROUND=1` (never activates, ignores clicks, doesn't
save the window frame, sits under all other windows and keeps rendering) and `SHENPIAN_SIZE=1280x800`; then `screencapture -l <window id>`.
Quitting (or closing the window) with unsaved shot edits on 成片 asks first, like the browser tab did.

## Agent control

`scripts/shenpian` lets an agent open / switch / seek / look; nothing else. Picks, 审片通过, save, render and export
are not reachable from it (they count as his approval or change his work).

    scripts/shenpian open 126 --tab cut --t 83.5 [--background]   # ep number or a project path (other folders: read-only)
    scripts/shenpian open 127 --tab raw --clip DJI_20261031070701_0433_D --t 12
    scripts/shenpian status                 # JSON: running, project, tab, t / clip, dirty, ports, window_id
    scripts/shenpian screenshot out.png     # screencapture -l of the window; the app is not activated
    scripts/shenpian quit                   # refused while 成片 has unsaved edits

Under it: the `shenpian://open?ep=126&tab=cut&t=83.5` (or `path=<project>`, `clip=`, `bg=1`) and `shenpian://quit`
URLs (Info.plist, registered by build.sh). The Swift app hands open URLs to the shell page, which asks
`app_server.parse_agent_url` what they mean (open only) and then opens / switches / seeks like a click would; it never
switches away from unsaved edits. The shell posts what it shows to `/api/app/state` (127.0.0.1 only); the backend
writes `~/Library/Application Support/审片/server.json` (its port, the app pid, the window id) and removes it on exit.
`--background`: if the app isn't running it starts under all his windows (`SHENPIAN_BACKGROUND=1`: no focus, no
clicks, keeps rendering so screenshots work); if it is running the URL goes with `open -g` and the app stays where it
is. A later open without `--background` brings the window forward as a normal window.
When the app isn't running, `open` starts it with the episode in its environment (`SHENPIAN_OPEN/TAB/T/CLIP`; foreground
via `open -a … --env`) rather than sending a URL into a starting app. app.log gets an `[app …]` line per agent URL.
Tests against a separate copy: `SHENPIAN_APP=<copy.app> SHENPIAN_SCHEME=<its scheme> SHENPIAN_STATE=<dir>/ports.json
SHENPIAN_LOGS=<dir> SHENPIAN_PORTS=9200-9299`; start copies directly (an unsigned rebuild opened by Launch Services
asks him again for Desktop access).

## Sidebar

Every `~/Desktop/<N> - <name>` with `02 - Export/edit/`, newest first, with one chip read from files:
已上传 (`publish_prep/youtube_ids.json` has `long`) > 已通过 (「审片通过」 in the app) > 有问题没答
(`questions.json`) > 待审片 (a preview exists). 「打开其他文件夹…」 opens any project folder (e.g. on the
external drive) **read-only**: its servers run with `--read-only` (every POST refused, no storyboards, no caption
proofreading) and pick buttons are hidden.

## 本地视频 (any video, not an episode)

Drag one or more videos anywhere onto the window (creator 11/16: QuickTime has no 2×). `DropWebView` in `main.swift`
takes file drags itself (WebKit would otherwise navigate to the file; text/link drags stay WebKit's), brings the window
forward and hands the real paths to `shell.localDrop`, which POSTs them to `/api/local/add` (`src/editor/local_player.py`).

- Each file is **copied** into `~/Movies/审片播放器/` (created on first use); the original is never moved or changed.
  Same APFS volume (Desktop, Downloads) = `clonefile`, instant and no extra space; another volume (external drive) =
  a chunked copy with a progress line in the sidebar, and meanwhile the player plays the dropped original via
  `/local/src/<job id>` (only that file, only while its copy runs), then switches to the copy at the same moment.
  Same name + same size already there = no second copy; same name, other file = `name (2).mp4`.
- Sidebar section 「本地视频」 (below the episodes) = whatever video is in that folder, newest first, so files put there
  in Finder show up too. Hover a row: 「在 Finder 中显示」 and 「从列表移除」 (asks first; the copy goes to the Trash via
  `FileManager.trashItem` in Swift, nothing is deleted outright).
- The player (`/local/play`): the 成片 player's look (bar always visible; in fullscreen it fades after 2.5 s), speeds
  0.75× / 1× / 1.25× / 1.5× / 2× / 3× (last one remembered), Space/K play-pause, ← → 5 s, J L 10 s, `[` `]` speed,
  F fullscreen, M mute, Esc leaves fullscreen. Position per file is remembered (watched to the end = from the top next
  time); both live in `~/Library/Application Support/审片/local_player.json`. mp4 / mov / m4v / webm; mkv only if
  WebKit knows its codecs, otherwise the page says so.
- The server serves only regular files directly inside that folder (symlinks resolved, no `..`, no hidden files).

Agent: `scripts/shenpian local <file> [--background]` does the same as a drag (copy in, then show it in the player);
`shenpian://open?local=<name>` shows a video already in the folder; `status` reports it as `local`.

### 批注 on a 本地视频 (and 「address comments」)

The 「批注」 button in the player's control bar (or C) opens a notes rail for that video (off by default, remembered
per video). Not a chat: nothing is announced, no agent is involved. A note keeps the media time where he started
typing (the video pauses there; Enter saves and plays on), an optional 「框选」 box (x, y, w, h as 0–1 of the frame),
and can be edited, deleted or ticked ✓ (resolved). Clicking its time (or its yellow mark on the progress bar) seeks
there and draws the box. 「复制全部批注」 copies the markdown below without image links, for a cloud session.
Code: `src/editor/local_comments.py`.

Where it is written (nowhere else; the video files are never touched):
- `~/Movies/审片播放器/.comments/<video name>.json`: the app's store and the source of truth for text, time, box.
- Next to the ORIGINAL file the video was dragged in from (`local_player` remembers it; for copies made before that,
  a Spotlight file with the same name and size): `<stem>.comments.md` and `<stem>.comments/c<id>.jpg` (the frame,
  ~1280 wide, box drawn). Rewritten on every add / edit / resolve / delete. Original gone or folder not writable =
  only the app store, and the rail says so.

**For a session told 「address comments」 about a video:** read `<stem>.comments.md` next to that video (frames in
`<stem>.comments/`), or run `scripts/shenpian comments <video path or name>` (same markdown, absolute frame paths).
Open items look like

    - [ ] [01:23.4] 字幕太快（框选 0.25,0.50,0.20,0.10） [画面](<春风又绿_幕后_v7.comments/c3.jpg>) <!-- id:3 -->

Fix them, then mark each one done by changing its `- [ ]` to `- [x]` in the md (only the checkbox; keep the
`<!-- id:N -->`). The app reads the ticks back the next time it reads that video's notes (opening it, or every 10 s
while the rail is open) and rewrites the md from its json (resolved items move under 「已解决」); edits to the text in
the md are not read back.

## Tabs (hidden when empty)

| Tab | Page |
|---|---|
| 封面 ⌘1 | `thumbnail/editorial.html` or `review.html`, plus a 「选这个」 strip from the newest `thumbnail/v*/covers.json` |
| 素材 ⌘2 | the raw-footage page (footage_player) |
| 成片 ⌘3 | the cut review page (review_server); a note says so when there is no `edl.json` |
| 终版 ⌘4 | `final_page.py` on the footage server: the `render --final` master (`02 - Export/<project>.mov`; any other .mov/.mp4 there counts too, newest first, with a version picker), with name / duration / size / render time. Streamed with Range (206), never read into memory or transcoded, so 7–14 GB masters scrub fine. No master yet → 「还没有最终成片」 (with render progress while `--final` runs). Same chat; notes carry `ctx = {final, final_t, page: "final"}` and read `[终版 m:ss.s]` for agents |
| Shorts ⌘5 | new page: each `02 - Export/shorts/*.mp4` with its cover and hook/label from `edit/shorts/<name>.json`; same chat (notes carry `ctx.short`); 倍速 1× / 1.5× / 2× for all Shorts, remembered by the shell (`shenpian.pref.shortsRate`, postMessage `pref` / `prefGet`) |
| 标题 ⌘6 | newest `thumbnail/**/feed_sim*.html`, plus title candidates from `publish_prep/metadata_final.txt` (or `draft_metadata.md`) |

## Chat filter

The 「和 Agent 聊」 header has a 筛选 menu: 全部 / 原片 / 成片 / 终版 (+ Shorts when there are any), each with its note count,
by each note's `ctx.page` (older notes without it: by `clip` / `cut_t` / `final_t` / `short`); an agent reply goes with the
note before it. Display only, `chat.jsonl` is untouched. Each page opens on its own kind (素材 → 原片, 成片 → 成片,
终版 → 终版, Shorts → Shorts; creator 12/07), fullscreen chat included; a hand-picked filter lasts until he leaves the tab
(the shell's `pause` message) or opens another episode, then the page's own kind is back. Not remembered anywhere.

## Toolbar

Episode number + name, the open page's meta (e.g. 成片 9:35 · 80 段), the tabs, then the page's own header buttons
(保存 ⌘S / 导出成片 / 更新预览) and 审片通过. The page's header row is hidden in the app; `appbridge.py` relays its
buttons and meta to the toolbar, and a click is sent back to the page, which clicks its own button (same behaviour:
导出成片 still needs the second click, read-only pages have no buttons, ⌘S works from the toolbar too).
Switching episodes while 成片 has unsaved edits asks first; quick clicks through the list open only the last one.

## On the video pages (also in a browser)

- 框选: drag a rectangle on the picture; it is saved with the next comment as `ctx.box = [x, y, w, h]` (0–1) and
  drawn again when the comment's time is clicked.
- Keys (existing ones unchanged): J / K / L back · pause · forward (L or J again: 1× → 2× → 4×), `,` `.` one
  frame, C comment at this moment (in fullscreen C keeps switching the chat layout).
- In the app the 成片 player has no native controls (they collided with the speed buttons and the storyboard tip):
  the shot timeline (one segment per shot, question dots above) and a control row (▶, time, 1×–3×, mute,
  fullscreen) sit under the picture, and on the picture in fullscreen. In a browser the page is unchanged.
- R (and a small button), in the app only: 成片 → the same moment in 素材 (unused parts of the clip are shown);
  素材 → the same moment in 成片, or 「这段没用上」.

## Picks (「选这个」 / 「审片通过」)

Each click appends one line to `sessions/APPROVALS.md` (e.g. `- 2026-11-10 · 124 cover: E3_nanjinglu (v4) —
app 点选「选这个」`) and an event `{type, choice, at}` to `edit/app_picks.json`; a cover pick also writes
`thumbnail/CHOSEN`. Clicking 「已选 · 撤销」 appends a 撤销 line (lines are never deleted) and restores CHOSEN.

Tests: `./venv/bin/python scripts/test_app.py`.
