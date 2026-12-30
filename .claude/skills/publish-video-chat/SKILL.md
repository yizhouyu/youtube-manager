---
name: publish-video-chat
description: Publish a finished video to YouTube by just talking to Claude — no web UI (except a thin review page), no SRT required. You (the agent) pre-process the export, watch it via multi-pass frame extraction, design the thumbnail natively, write SEO metadata in the channel's own established style, run sub-agent critics, get one human review, then upload (video + captions + chapters). Generic: point it at any channel and it learns that channel's voice. Use when a creator points at a finished export and wants it published conversationally.
---

# Publish Video (conversational, agent-first)

The "just talk to me" publish flow. **You** (this Claude Code session) are the generator,
the thumbnail designer, AND the QA. You pre-process the export, watch it, design the
thumbnail by looking at frames, write metadata in the channel's voice, critique your own
work with sub-agents, show the human ONE review page, then drive the upload.

**Operating model.** The agent owns the decisions; the human reviews **once** before
publish and gives notes; the human's corrections feed a persistent memory so packaging
**personalizes over time** (see "Self-evolving loop"). Default to acting, not asking —
except where this skill says to confirm (privacy, ambiguous place names).

This skill is **generic**: it adapts to whatever channel it's pointed at by learning that
channel's style. The running example below is a Chinese-first bilingual travel channel —
treat that as *the example*, not a hard requirement.

Resolve the repo root as two levels up from this file:
`REPO="$(cd "$(dirname SKILL.md)/../.." && pwd)"`. Run everything from `$REPO`.

## Publish checkpoints — mandatory (creator, 2026-10-07)

A publish can be cut off by a usage limit or a context overflow, so it must be resumable from disk without double uploads.
After each P-step, record it right away. Record it as `./venv/bin/python -m src.editor.checkpoint "<project>" note "P<n> … <ids>"` plus a `sessions/STATE.md` line.
**Before any upload, check those notes and `videos.list`.** An id already recorded means: don't upload again, continue from the next step.

| Step | What it covers |
|---|---|
| P1 | Final render. Note the master path and LUFS/dBTP. |
| P2 | English SRT plus its critic pass. |
| P3 | Metadata plus its critic pass. **No 「第一天/第二天/第X天」 in titles (creator, 2026-10-15): viewers watch episodes independently**; the series day lives in the video's pill and the description. Titles come from a **3-agent title debate**, not one agent alone (creator, 2026-10-09). Three seats: a Bilibili viewer/editor, a YouTube packaging/CTR strategist, and a channel-voice guardian (calm, accurate). They propose, critique and rank each other's titles, then converge on the pick plus one A/B title alternative. Log it in `edit/publish_prep/title_debate.md`. **First read `sessions/taste/README.md`** (his picks and rejections). Titles must be short and spoken, with one concrete beat a stranger gets cold. If he says 「自己想」, skip the debate. Record his pick in the taste file (2026-11-08). |
| P4 | YouTube upload, scheduled. **Upload the master itself — never a re-encoded copy (creator, 2026-10-15: 「不要转 如果网速限制的话 我可以等到网速好点的地方继续传」).** Masters are 7–14 GB; on a slow link keep the upload resumable (persist the resumable URI, checkpoint) and let him continue on a better network. Note the video id and publishAt. |
| P5 | zh-CN and en caption tracks. |
| P6 | English localization. |
| P7 | Playlist position. |
| P8 | Bilibili upload, 审核 and dtime. Note the BV id. |
| P9 | Bilibili 合集. |
| P10 | Short(s), each with its own id. |
| P11 | Studio: location, end screen and A/B. |
| P12 | MANUAL_TODO section and the QUEUE row. |
| P13 | Cleanup, right after the upload is verified: delete `edit/preview.mp4`, `edit/previews/` and `/tmp/yt-editor/<project>`. Keep the master and the EDL. The big 4K cache (`seg_3840`, ~30 GB) must not wait for the upload: `render --final` drops it as soon as the master's length is checked; if a master was made with `--keep-cache` or by an older render, delete `/tmp/yt-editor/<project>/seg_3840` and `seg_1920` right after checking the master (creator, 2026-12-07). |

**Upload gates: match exact script names, never a generic pattern (2026-10-16).** A "link busy?" check using `grep upload_` matched Google Drive's crash-reporter arguments (`upload_folder`, `…pending_uploads`) and the director's own watcher (`upload_watch.py`), so 107's queue sat idle for 7 h. Match only `upload_long|upload_shorts|upload_bili|biliup`, exclude `crashpad|Google Drive`, and name watchers without "upload". Check a waiting gate's log within an hour of the previous upload finishing.

**Parallelize (creator, 2026-10-15: 「short 这种也不需要等到上传结束再做，确实是可以 parallelize 的」).** The numbers are for checkpoints, not a strict order. Cut and render the Shorts (from raw clips, by a separate sub-agent) while the long video is still in review or uploading — but only once the cut's *content* is settled: if a content pass (new explanations, cards, restored footage) is still running, wait for it to merge, since it may give better Short hooks (creator, 2026-10-15); only their *upload* (P10) needs the long video's id for the Related link, which can also be set later. Likewise P2 (English SRT) and P3 (metadata + title debate) can run alongside P1's render. Keep heavy work serialized through `render_lock.sh`, and never run a YouTube upload in parallel with a biliup upload on a slow link.

## Prerequisites

- **ffmpeg / ffprobe** on PATH. This build typically has **no `drawtext`** filter — build
  contact sheets **without text labels** and track frame order by filename/folder instead.
- **whisper.cpp** (`whisper-cli`) + a `ggml` model under `$REPO/models/` (for transcript & captions).
- **`./venv/bin/python`** with project deps (`googleapiclient`, `Pillow`, …).
- **`config/token.pickle`** present (YouTube OAuth done; auto-refreshes). For **captions** the
  token needs the **`youtube.force-ssl`** scope — in this setup it already has it. If a caption
  insert fails with an insufficient-scope error, delete `token.pickle` and re-auth once.
- **`npx`** (Node) for **lavish-axi**, the thin HTML review tool (the only "UI" in the loop).

## Folder convention

```
NN - Place Name/
├── 01 - Unedited/        # raw clips — IGNORE. Never read, never touch.
└── 02 - Export/
    ├── NN - Place Name.mov   # the finished cut (often 4K)
    └── thumbnail/            # deliverables get saved HERE
```

- Always work from `02 - Export/`. **Never read `01 - Unedited/`.**
- **Deliverables** live in `02 - Export/`: base image, final thumbnail, `metadata_final.txt`,
  cleaned `captions.srt`, `proposals.md`.
- **Scratch** (extracted frames, contact sheets, raw transcript copies) goes to **`/tmp`** to
  keep project folders clean. The exception is the pre-process artifacts the script writes
  into `02 - Export/` (audio/transcript/scan); those are fine to leave.

## Step 1 — Pre-process (and QA the export)

Run the reusable pre-processor so later review is instant:

```bash
scripts/preprocess_video.sh "NN - Place Name"
```

It finds the export, extracts mono 16k audio, transcribes it (whisper, Chinese) to
`transcript.txt`, and lays a coarse 12-frame contact sheet (`thumbnail/_scan.jpg`). Idempotent.

**This doubles as a QA pass — do it before anything else:**
- `Read thumbnail/_scan.jpg`. If most sampled frames are **dark / "Media Not Found"
  placeholders**, the export is **broken** → ask the human to re-export; do not proceed.
- **Verify the export's CONTENT matches the folder**: duration looks right (`ffprobe`) and a
  glance at the frames is the place the folder names. A mismatched/stale export is common.
- **NEVER delete or rename an export until you've verified it's the correct, intact file.**

## Step 2 — Understand before writing

Read the **transcript** AND look at frames — packaging is only as good as your understanding.
Treat the transcription as the **single upstream artifact**: it feeds captions, chapters, the
description hook, tags, and a **proper-noun glossary**.

- From transcript + frames, build a glossary of every place / restaurant / landmark name.
  Keep a **persistent channel-level vocab** of recurring names (hosts, signature spots, brands)
  and merge it into each video's glossary so spellings stay consistent across the channel.
- **Web-search any uncertain proper noun** to get the correct spelling (ASR mangles mixed-in
  English names). Confirm genuinely ambiguous ones with the human in a short Q&A — this is the
  authoritative glossary for metadata AND caption cleanup.
- Map the timeline (which place at which timestamp) — you'll reuse it for chapters.

**Delete previews as soon as the YouTube long is verified (creator, 2026-10-22).** 「要保留那些所有能够还原这个影片的工程文件，但是 preview 应该是可以删」.
- Run `venv/bin/python scripts/cleanup_previews.py --apply` right after the YouTube long video is verified as processed. That step stands alone: don't make it wait for B站 or the full verify. 112's cleanup never ran because an unrelated playlist check failed.
- The script removes only `edit/preview.mp4` and `edit/previews/`. It keeps everything needed to rebuild the film: EDL, masters, captions, scripts, cards, music, sources.
- The hourly loop runs it in dry-run mode, and runs it with `--apply` when it lists anything.
- Before moving a finished episode to the drive, run it too.

**Everything uploaded is public (creator, 2026-10-22).** That covers the video, captions, on-screen text, titles, descriptions, comments, covers and Shorts. Never include his sensitive information:
- address or home area details;
- lodging names;
- family, companion or pet names;
- accounts, emails, phones, plates or IDs visible on screens, documents or receipts;
- finances, health, or work-internal details.

His AI and editing workflow is fine to publish. Check for these in QA and before every upload.

## Step 3 — Covers: one photo, one concrete line

**This is the default for every episode (approved 2026-12-30). It replaces the earlier styles: collages, diagonal seams, photo cards, yellow accents and stroked type.**

**The photo**
- One photo of our own fills the whole frame. No collage or grid, no cream or paper margins, no white borders, no second photo on top.
- Prefer people or hands in the middle of doing something: raising two cups, holding food, walking into a place, pointing at an animal. An animal, a dish or a view on its own is the fallback.
- Light with a mood: sunset, a beam of light in the dark, clear sky over green hills.
- People on camera are the creator, companions and guides who are in the video, never a passer-by's face. Faces are whole, sharp and natural: eyes open, not mid-word, no odd angle.
- Use only moments that are in the cut, and keep the photo real. Crop, retouch and overall tone are fine; never move, remove, add or swap anything, and no AI-generated images.
- The subject still reads at 168 px. If a stranger can't tell in one line why to click, change the photo, not the styling.
- Night, a festival, extreme weather and animals did better in the 2026-11 outlier studies, so look for those moments first.
- **Sharpness:** scan ±1 s around the moment and keep the frame with the highest Laplacian variance. Never enlarge a crop past the source resolution; look at 100% and drop soft ones.

**The words**
- Big text says one concrete thing that happens in this episode: a real number, a contrast or a result (「爬了800级台阶」「以为是小店，坐了300人」). About 2–8 characters, at most two lines, three only when the space is narrow. A place name alone, or a line that fits any episode, is not enough.
- Every number and claim is in the video. No question on the cover, no hype, no bargain words (免费、便宜、只要…元).
- The place goes small above the big text, Chinese + English (「某国 SOMEWHERE」). One more small line underneath is optional and only supports the big one.
- Cover and title say two different things that belong together.
- White, no stroke, no yellow, no arrows. Slanted and growing from left to right, in Smiley Sans 得意黑. The photo behind the letters is softly darkened.
- Put it on sky or a dark, calm area. It never touches a face, hat, animal face or whatever the hands hold.
- **All episodes of one trip or series use the same lettering** and the same place-name treatment; only words, position and photo change.

**The process**
1. **Find moments.** `_scan.jpg` gives the arc; re-extract the hot windows every ~1 s (contact sheets in `/tmp`), then pull the finalists at full resolution. Look through the phone album too.
2. **Offer about 8 photos from different scenes**, numbered, not one photo in 8 layouts. Fewer is fine when the footage is thin; never pad with weak ones. Numbers continue across rounds and are never reused (「9 · …」 at the start of `title`). Leave out `big` in the tool for photo-only candidates, or add draft words when they help him choose. He picks in 审片.app.
3. **Letter the picked photo**, and the whole trip together, with `scripts/make_cover.py`. The lettered version gets a new number and its `title` names the photo it came from.
4. **Check every cover, both shapes:** the tool runs `face_check.py` and looks for text on faces. It can't see people from behind, animals or held objects, so look at full size yourself. Then look at 168 px (the tool writes a sheet to `/tmp/covers_168.png`): the big words must read at once; the small lines don't have to.
5. **A sub-agent that did not make it** looks at full size and 168 px before he does: text on the subject, clogged counters (画, 最, 贵), anything the video doesn't show, the 16:10 version separately.

```bash
./venv/bin/python scripts/make_cover.py --photo <photo.jpg> --out "<project>/02 - Export/thumbnail/v2" --id 9_stairs \
    --big '爬了/800级台阶' --small '从山脚走到山顶' --place '某地 SOMEWHERE' --at bottom-left --size 260
```
For a round or a trip, use `--config` with shared `defaults`; the file's docstring lists every option. Each cover gives `<id>_youtube.jpg` (1920×1080), `<id>_bilibili.jpg` (1920×1200, cut again from the photo, never padded), `<id>_360.jpg`, `<id>_168.jpg` and a `covers.json` entry. A cover that fails the face check is not listed; add `face_ok` with the reason only after looking at full size.

**A new round goes in the next `thumbnail/v<N>/`.** The app shows only the newest folder, so carry the older candidates over with `--keep-from <old folder>`. He may have the app open: build the round somewhere else, check it, then move the folder in. Never write `thumbnail/CHOSEN` or `app_picks.json`; only his click does.

After he picks, copy the chosen `<id>_youtube.jpg` and `<id>_bilibili.jpg` to `thumbnail/thumbnail_youtube.jpg` and `thumbnail/thumbnail_bilibili.jpg` for the upload steps. The cover's moment also appears in the first seconds of the video.

**Platform specs (checked 2026-09)**

| | YouTube | Bilibili 封面 |
|---|---|---|
| Aspect / size | 16:9; min width 640 (up to 3840×2160 accepted) | **16:10**; recommended ≥1146×717, min 960×600 |
| Max file | **2 MB via mobile app**; 50 MB desktop Studio & Data API | 5 MB |
| Formats | JPG, PNG | JPEG, PNG |

Sources: [YouTube Help 72431](https://support.google.com/youtube/answer/72431),
[Data API thumbnails.set](https://developers.google.com/youtube/v3/docs/thumbnails/set), Bilibili
Open Platform 封面上传 spec (mirrored at [bilibili.apifox.cn](https://bilibili.apifox.cn/api-23705555);
the official help center has no public cover page). Cards overlay the duration (bottom-right) and, on B站, play and
弹幕 counts (bottom-left), so prefer a spot higher up when the photo allows it.

**Keep the original images next to the covers (creator, 2026-10-22).** Every frame or photo used in any cover candidate is saved untouched, at native resolution, in `02 - Export/thumbnail/editorial_src/`. Name each file `<clip>_<seconds>.png/jpg`; for stills or renders, name it after its source. A line in THUMBNAILS.md says which cover uses which file. Purpose: later collages of covers across episodes. Never keep only the composited cover.

**Outlier scan + feed simulator (2026-11-08, research `video_CFbnVpSsDFQ` #1; CTR is 1–3%):**
- **Monthly:** run `./venv/bin/python scripts/outlier_scan.py --ours`. It uses yt-dlp, no API quota. Channels are in `sessions/growth/reference_channels.txt`. Output is `sessions/growth/outliers_<date>.md/.json`. Before writing the cover/title brief, read the latest file and borrow 2–3 *frameworks* from it, not topics.
- **For every cover pick, before showing covers to the creator:** run `./venv/bin/python scripts/feed_sim.py <cover(s)> --title "<title>" [--title2 …]`. It writes `sessions/growth/feed_sim.html`: our cover(s) shuffled among ~11 real outliers at 360 px (Home) and 168 px (sidebar). Open it and ask "does ours stand out within 2 seconds?" before pressing 「显示我们的」. Drop or rework any candidate that disappears. Put the feed_sim link on the review page.

**Local review pages get a favicon (creator, 2026-09-29):** every HTML page made for the creator
(thumbnail `review.html`, Shorts compare pages, …) includes a clean favicon so its tab is
recognisable: `from src.editor.favicon import link` → put `link("thumb")` (or "short"/"cut"/"raw")
in `<head>`, plus a `<title>` with the episode number and name.

## Step 4 — Metadata in the channel's OWN style

**Titles: the default since 2026-12-30.** These rules win over the example patterns further down.
- **The first half has the place + one concrete thing that happened.** A stranger who has seen no other episode gets it. Put the famous, searchable name first and never hide the place for suspense.
- **A real number when there is one:** how many, how long, how old, what it cost. It matches the video exactly.
- **A contrast when there is one:** what we expected, what we got (「以为是街边小店，进去坐了300人」).
- **Say what we did**, not 「某地游记」 and not a list of sights.
- 20–32 characters on YouTube, spoken Chinese, clear on one reading. Bilibili stays shorter (below).
- Title and cover text are two different facts that support each other. A question is fine in a title when the video answers it, never on the cover.
- **Not:** 第几天, 第几集, Part numbers; 惊喜连连, 震惊, 谁懂啊, 勇闯, 揭秘; keyword piles; anything the video doesn't show or that isn't verified; 「没有定论」「查不到」.
- **Why:** in 1,309 titles from 15 Chinese travel and food channels (2026-12-30), each channel's top quarter by views against its bottom quarter: a specific number 42% vs 27%, a price 11% vs 5%, a contrast such as 「没想到」 12% vs 6%, 「最 / 第一 / 唯一」 25% vs 16%. This is correlation, from channels larger than ours. In the 2026-11-09 studies 「第一次 / 最 / 竟然 / 攻略」 alone did nothing, so use such a word only when it states a fact.
- Later parts of a series average ~0.58× of the first, so the **first episode of a trip gets the strongest packaging**.

**Packaging rules from research (2026-10-01, our data + platform guidance):**
- **Package the topic before editing.** One famous, nameable thing per episode. Topic choice explains far more than styling does.
- **Bilibili title** (creator approved short titles, 2026-10-01; applies to every episode not yet uploaded)
  - Bilibili's official guidance: ≤18 characters, ideally 10–15.
  - Lead with a number, a contrast or a named highlight.
  - No English suffix and no long list titles. Our 84–88 list titles had about 0.2% cover/title CTR against a peer median of about 1.8%.
- **The two platforms get *different* titles.**
- **Test & Compare**
  - Picks its winner by watch-time share.
  - At our view counts most tests end inconclusive. Prefer concept-level variants, and test evergreen videos.
  - Never act on early "winners".
- **Shorts**
  - Set the Related video, and add a spoken CTA while pointing at the link. `make_short.py`'s default CTA does this (creator, 2026-10-04): 「完整版👇 点左下角的链接」 with a yellow arrow at the Related-video chip (bottom-left, just above the channel name), a synthesized bell (`assets/sfx/cta_bell.wav`) when it appears, and the spoken line 「完整版在左下角，点进去看」 (edge-tts Yunxi), placed after any speech. No 「关注」 pill: viewers didn't know the Short links to the full video. Note captions sit centred on their dark plate. Check `_check/frame_cta.jpg` and `frame_note_*.jpg`.
  - Replacing an already scheduled Short (only with the creator's OK, and only while it is private): save the old video's snippet/status/recordingDetails + playlist position to `<slug>.old_meta.json`; upload the new file with the same title, description, tags, cover, publishAt and recording date; verify it with `videos.list`; only then delete the old one. A deleted video leaves a "Deleted video" placeholder in the playlist: remove it, then put the new id back at the old position and re-check the order.
  - Judge Shorts by engaged views and Related-link clicks, not raw views. Since 2025/2026, views count on start.
- **Series and 合集:** keep every trip in a playlist and 合集, numbered, so viewers can subscribe to it.


**Learn the channel first — don't invent a voice.** Pull recent uploads and read the patterns
(title formats, tag mix, description skeleton, hashtag count). This is what makes the skill
generic: it adapts to whatever channel it's pointed at. Also pull the channel's
**top-performing titles** (sort by `viewCount`) and benchmark new titles against what actually
*won* on this channel, not just what's recent.

```bash
./venv/bin/python - <<'PY'
import sys; sys.path.insert(0, '.')
from src.auth.youtube_auth import YouTubeAuthenticator
from src.youtube_client.client import YouTubeClient
import json
svc = YouTubeAuthenticator().get_youtube_service()
vids = YouTubeClient(svc).get_all_channel_videos()
vids.sort(key=lambda v: v.get('publishedAt',''), reverse=True)
for v in vids[:15]:
    print(json.dumps({'title':v['title'],'tags':v.get('tags',[]),
                      'desc':(v.get('description','') or '')[:240]}, ensure_ascii=False))
PY
```

Reuse what you see. **Example channel** (Chinese-first bilingual travel) patterns:
- **Titles** — Chinese-first, written by the title rules at the top of this step; English goes in the localization.
- **Tags** — ~12, mixed Chinese + English, proper nouns first then generic.
- **Description** — first line 3–5 hashtags, then a hook, a `你好！欢迎…` intro, then a 📍
  route list with 1️⃣2️⃣ markers. Preserve music credits / links. Note if it continues a series.
  If the episode has a route map, end the description with the line `地图数据 © OpenStreetMap contributors`. The map itself carries no credit (creator, 2026-10-20).

**Viewer pass on the description, every video (creator, 2026-10-22):** 「以后你也要有这种观众小弟的来回来搞这个 YouTube 简介」. Before upload, a viewer sub-agent reads the title, the first 2 lines shown before 展开, the full description, chapters, tags and the pinned comment, the way a real viewer below the video would. It returns concrete rewrites: a hook in the first line, where to start watching, a one-line channel intro, cuts to anything redundant, AI-sounding or internal, B站 adaptations (no clickable links; tags), and a pinned question a new viewer can actually answer. You decide what to apply and show him the result. First run: 123 (moved the date out of line 1, deleted an internal note that leaked unlisted playlist IDs).

**Goal = max discoverability.** Draft **3 options** built on different facts of the episode, each
with `title`, bilingual `description` (Chinese with keywords up front, `---`, then English),
`tags` (8–12 mixed), `hashtags` (3–5). Keep the title hook and the thumbnail text **distinct**
(curiosity gap), not repetitive. Write the working draft to `02 - Export/proposals.md`.
Write it the way the channel's own descriptions read. Avoid AI-isms such as strings of punchy
fragments, stacked numbers, "不是…而是…", dash-heavy lines and empty hype words. The accuracy
critic in Step 5 flags them (Deedy Das, "Opus video workflow", LinkedIn 2026-09: https://lnkd.in/p/g34Cz6pf).

## Step 5 — Critique with sub-agents

Before the human sees anything, **propose then adversarially improve**. Spawn sub-agent critics:
- a **CTR critic** — attacks the cover + title packaging (big words legible at 168 px? one concrete
  thing? natural faces? do cover and title repeat each other?).
- an **SEO / accuracy critic** — attacks discoverability and correctness (keywords up front?
  proper nouns spelled right vs the glossary? tags on-channel? claims match the footage?).

Fold their notes back in, then finalize `metadata_final.txt`.

## Step 6 — Human review (ONE page)

Build **one** HTML review page and open it with lavish-axi (the only UI). Show the **finished,
text-on-image thumbnails** (never bare base images) plus all metadata; the human approves or
gives notes.

1. Write `review.html` into a folder with its image assets; reference assets by **relative**
   paths (lavish serves the file's own dir). Copy rendered thumbnails next to it.
2. `npx -y lavish-axi review.html` (opens browser).
3. `npx -y lavish-axi poll review.html` as a **background task**; wait, never kill it (feedback
   persists across re-runs). The page's submit calls `window.lavish.queuePrompt(...)` then
   `sendQueuedPrompts()`; the poll returns that text. Apply it.
4. Continue the loop with `--agent-reply "<msg>"`; `npx -y lavish-axi end review.html` when done.

## Step 7 — Publish

**Always ask privacy each time** (`public` / `unlisted` / `private`, or scheduled `publish_at`
ISO time — suggest `unlisted`/`private` for a first self-check). Set recording date (default to
footage capture date), category, and `defaultLanguage`.

**Playlist** — add the video to the right playlist. List the channel's playlists, match one by
name (e.g. a travel playlist), pass its id as `playlist_id` to `start_upload`, and for
already-uploaded videos add them with `playlistItems().insert`:
```bash
svc.playlists().list(part="snippet,contentDetails", mine=True, maxResults=50)   # find the id by title
```
Viewers browse by place, so a travel video goes into its **regional playlist**
(the old catch-all "旅行 | Traveling" was deleted on 2026-09-28):
- **Its regional playlist:** a state, region or city ("阿拉斯加 | Alaska", "加州 | California",
  "美东 | US East Coast", …). The local map is in `sessions/playlists.json`. If the place is new,
  create a regional playlist named "中文 | English", public, with a one-line bilingual
  description, then add the video to it.

Keep each playlist in chronological order. Newly created playlists can 404 for a few seconds, so
retry the first insert.

**End screen (creator's standard, Studio only; the API can't set it):** every long video gets a
**Subscribe element + a Video element set to "Best for viewer"**, both over the last ~20 s
(e.g. 7:11–7:31 on a 7:31 video). The edit already reserves 15–20 s of calm B-roll/end card for it.
Add it in Studio right after upload (scheduled videos accept it): Editor → End screen + → Apply template → **"1 video, 1 subscribe"** (the default template; its video element is "Best for viewer"), save. Shorts can't have end screens.

**Tell English viewers the subtitles exist (creator, 2026-10-10):** viewers whose YouTube UI is English see
the `en` localization, but nothing tells them an English caption track exists. So the `en` localized title ends
with ` [English Subtitles]` (keep ≤ 100 chars) and the `en` description starts with
`English subtitles available: turn on CC (or ⚙ Settings → Subtitles → English).` + a blank line. The Chinese
default title/description stay unchanged. (The API may take ~20 s to show the update.)

**Bilibili pinned comments (2026-10-15):** the API route is unreliable (the first `reply/add` for 100 was silently filtered;
`reply/top` returned -404). In the creator's Chrome the comment area loads (wait ~5 s, scroll down): click the box, type,
click 发布 (it sits below the box and shifts when the video autoplays: take a screenshot first). Pin through JS because the
comments are nested shadow DOM: collect every `bili-comment-menu`, pick the one that contains my comment's thread, and
click its `<li>` whose text is `设为置顶` (menus on others' comments also list 举报/加入黑名单 — mine does not). Verify with
`GET x/v2/reply/main?oid=<aid>&type=1&mode=3` → `data.top.upper`.

**YouTube Studio A/B (thumbnail only), reliable sequence:** open the A/B dialog → click "Thumbnail only" → tag file input #2
via JS → `file_upload` the challenger → "Set test" → **click the page's "Save"** (it turns active; without it nothing is
created) → reopen the A/B dialog and confirm "Test running…".

**English audio tracks (multi-language audio) are NOT available on this channel yet (checked 2026-10-10):**
Studio → Languages shows the English row with no "Add" under Audio (the only file input is for captions).
YouTube gives it to a subset of channels with Advanced features. Until it appears, ship English as captions
+ localized title/description; keep `audio_en.wav` for later. Re-check the Audio column occasionally.

**A/B test right after upload (creator, 2026-09-29):** if browser access is available, set it up in
Studio immediately (Details → thumbnail/title "A/B Testing" → "Thumbnail only" or "Title only";
avoid the combined mode, which confounds). Default: thumbnail-only, the creator's pick vs 1–2
alternates; title-only on a few episodes. Save the page afterwards. No browser → add a MANUAL_TODO line.
Uploading the challenger via claude-in-chrome `file_upload`: the page has 4 `input[type=file]`; index 0 is
the Details page's MAIN thumbnail uploader (off-screen), 1–3 are the dialog's slots. Uploading to index 0
silently replaces the main thumbnail draft (the dialog's slot 1 then shows it). Tag index 2 (slot 2) with an
aria-label via JS and `find` it; switch to "Thumbnail only" only after the dialog has finished opening.
If slot 1 shows the wrong image, reload the page without saving. Copy the image to the scratchpad first
(file_upload only accepts session-readable paths).
Heads-up: several Chrome instances may be connected; make sure the Studio page shows the main
channel before changing anything.

**Location = the city (creator, 2026-09-29):** set Studio's video location to the city/town
(e.g. "San Diego, California", "Albuquerque, New Mexico", "Carlsbad, New Mexico"), not a park,
landmark or venue.

**Video location** — ⚠️ **cannot be set via the API.** `recordingDetails.recordingDate` writes
fine, but `locationDescription` is silently dropped (YouTube removed location writes). Don't
waste a call on it — instead **surface the location string** (e.g. "Sarasota, Florida") for the
human to set manually in Studio → Video details → Recording date and location.

```bash
./venv/bin/python - <<'PY'
import sys, time; sys.path.insert(0,'.')
from src.uploader import start_upload, upload_progress
uid = start_upload(
    video_path="<abs .mov>", thumbnail_path="<abs thumbnail_youtube.jpg>",
    title="<chosen>", description="<chosen>", tags=[...], hashtags=[...],
    privacy_status="unlisted",          # ALWAYS confirm with human; or public/private
    publish_at=None,                    # ISO8601 for scheduled
    recording_date="2025-11-29",        # YYYY-MM-DD from footage (location is NOT API-settable)
    playlist_id="<travel playlist id>", # add to the channel's playlist
    cleanup=False,                      # NEVER delete the source
)
while upload_progress[uid]["status"] not in ("completed","error"):
    p = upload_progress[uid]; print(p["status"], p.get("progress"), p.get("stage")); time.sleep(5)
print(upload_progress[uid].get("video_url") or upload_progress[uid].get("error"))
PY
```

**Captions** (after the video exists, so its `videoId` is known). **Accuracy matters** — the
`small` model is too error-prone (it mangled dish names: hushpuppies→"conch fritters",
"土豆+洋葱圈"→"火腿通心粉"). Use a strong model and ground the cleanup in the glossary:
1. Write a per-video `02 - Export/glossary.txt` (proper nouns: places, dishes, brands), then
   run **`scripts/transcribe_accurate.sh "NN - Name"`** — it uses **`ggml-large-v3-turbo`** +
   the glossary as `--prompt` (`--carry-initial-prompt`) + **VAD** (kills hallucinated
   repetition) and writes `captions_raw.srt`. (You can't ingest audio directly, so model +
   glossary is the lever; for hard segments, optionally cross-validate a second model. Run with
   `-ng`/CPU — Metal can crash on exit cleanup.)
2. **LLM cleanup pass — be CONSERVATIVE** (result-certainty: once a model is free to rewrite,
   it "fixes" correct lines into wrong ones). Only change **high-confidence** proper-noun /
   dish-name / obvious-garble errors against the **confirmed glossary**; do NOT freely reword.
   Enforce **whole-transcript entity consistency** (a name heard two ways → unify everywhere).
   **Prefer under-correcting to mis-correcting** — leave a clumsy-but-correct line alone, and
   never invent content (we once "fixed" 很穷的 into a marmot we never saw). Keep timecodes
   byte-identical. Save `02 - Export/captions.srt`. Don't whack-a-mole individual errors — re-transcribe.
   Optionally re-split over-long cues into short readable lines with `scripts/resplit_srt.py`
   (≤~16 chars) — but make it **word-boundary aware** so it never breaks an English proper noun
   (e.g. "Beluga Point"); the naive char-wrap will, so verify before uploading.
3. Upload: `./venv/bin/python scripts/upload_captions.py <video_id> "<abs captions.srt>"`.
   Gotchas: needs **`youtube.force-ssl`** scope; a **409** means a same-name track exists →
   `captions.update` (or delete + re-insert); don't crash a re-run.
4. **English subtitle track (creator, 2026-10-01; every video from 95 on).** Most viewers are
   Chinese, so English is never burned in. It's an extra YouTube track that foreign viewers can turn on.
   - **When:** only **after the creator approves the cut** (审片 can still change the Chinese captions)
     and before upload. Translate the *final* `edit/captions.srt` produced by the `--final` render.
   - **What to translate:** every cue, including editor notes and TTS lines.
   - **How to translate:** keep cue timings byte-identical. Use natural, concise English, not literal.
     - Proper nouns use their real English names (Point Loma, Nassau Hall, Huntington).
     - Dish names use their English or menu names.
     - Drop Chinese-only glosses such as "（加料薯条）".
   - **Save and upload:**
     - Save it as `02 - Export/captions.en.srt`.
     - Have a critic subagent check it against the Chinese SRT for meaning and names.
     - Upload it with `scripts/upload_captions.py <id> <captions.en.srt> en English`.
   - **Quota:** about 400 API units per track. Budget it with the upload.

**Chapters (do this).** Add description chapters with accurate timestamps read from
`captions.srt` (match each route landmark to where it's first mentioned + that cue's start
time). YouTube rules: first chapter `00:00`, ≥3 chapters, each ≥10s, ascending; titles short
and concrete (`01:32 Ca'd'Zan 海景豪宅`). A wrong timestamp is worse than none.

**A/B Test & Compare** — YouTube's native title/thumbnail test is **Studio-desktop only, not in
the API, and not available on private videos**. You can't trigger it programmatically. So
**keep 2–3 finished covers (different photos, same lettering) + 2–3 title options** per video (done in Steps 3–4)
and hand them off for the human to load into Studio → video → ⋮ → Test & compare once the video
is public. Feed the winner back into the Step 8 packaging log.

Report the resulting URL (or error).

## Step 7.5 — Mirror to Bilibili (optional; reuse everything)

**When:** ONLY as a mirror of a video you just prepared for YouTube — never start from Bilibili.
The creator says "顺手也传 B 站 / mirror to Bilibili". Reuse the finished assets; add nothing new.

**Tool & auth:** `~/.local/bin/biliup` (biliup-cli, Rust CLI). Cookies at
`~/.config/biliup/cookies.json` (kept OUT of the repo). Global `-u <file>` goes BEFORE the
subcommand. Login is the human's one-time job: `biliup -u ~/.config/biliup/cookies.json login`
(QR scan with the Bilibili app). Cookies last ~30 days → `biliup -u … renew`; if that fails,
ask the human to re-scan. There is **no official individual upload API** — biliup wraps the
web/app creator endpoints (inherent ToS risk; keep it human-paced, one video at a time).

**Field mapping (YouTube → Bilibili), all reused:**
- **video** = the finished export `02 - Export/<NN - Name>.mov`. ⚠️ the file is named the FULL
  project name (e.g. `74 - Alaska Glacier.mov`), not a short name — resolve the exact path with
  `find … -print0` and quote it (the path has spaces). A space-truncated `ls` will mislead you.
- **--cover** = `02 - Export/thumbnail/thumbnail_bilibili.jpg` (16:10 export from Step 3; make it now if missing).
- **--title** = the Chinese title from `metadata_final.txt` (B站 title ≤80 chars).
- **--desc** = Chinese-first, compressed to ~200–250 chars from the DESCRIPTION block: keep the
  hook + 📍 route; DROP the English half and the YouTube-specific "订阅/开小铃铛" line (B站 →
  "点赞关注/三连"). B站 tags are a separate field, so no leading `#hashtag` line in the desc.
- **--tag** = ≤10, comma-separated; reuse the channel-standard set
  (`美食,旅游,旅行VLOG,风景,美国,自然,户外,旅游攻略,公路,生活记录`) mixed with this video's place
  names; drop YouTube-only tags.
- **--tid 250** (出行) · **--copyright 1** (自制) · **--no-reprint 1** — the channel's confirmed
  defaults. If unsure of a partition, copy it from an existing video:
  `biliup -u … show <an existing travel BV>` → read `tid`.
- **--line txa** — fast overseas upload line (creator is in the US; ~1.7 MB/s, ~1GB ≈ 10 min).

**Privacy/timing — ASK the human** (don't assume): mirror **public now**, **scheduled**
(`--dtime <10-digit ts, ≥4h ahead>`, e.g. to match the YouTube cadence), or a **self-only test**
(`--is-only-self 1`). Default to asking before a first public mirror.

**Command** (run in the background — uploads take minutes):
```bash
~/.local/bin/biliup -u ~/.config/biliup/cookies.json upload \
  "$HOME/Desktop/NN - Name/02 - Export/NN - Name.mov" \
  --title "…" --desc "…" --tag "…" \
  --cover "$HOME/Desktop/NN - Name/02 - Export/thumbnail/thumbnail_bilibili.jpg" \
  --tid 250 --copyright 1 --no-reprint 1 --line txa
  # add --dtime <ts> to schedule, or --is-only-self 1 for a self-only test
```
Success prints a `bvid`; a fresh submission shows `state -30 审核中` (normal — it goes live after
review). Verify with `biliup -u … show <BV>`. Record the BVID next to the YouTube id in Step 8.

**合集 (season):** put every video into its regional 合集, the same grouping as the YouTube
playlists (阿拉斯加, 加州, 美东, 美国西南：亚利桑那·犹他·拉斯维加斯, …). biliup can't do this, so
use the script:
- `./venv/bin/python scripts/bili_season.py --list`
- `./venv/bin/python scripts/bili_season.py --season "<name>" --desc "<one line>" <BV…>`
- If biliup's submit fails with code 21566 (投稿过于频繁) after the upload, re-run with `--submit web`; nothing was created by the failed attempt.
- Change the cover of an already-submitted (even scheduled) video: `./venv/bin/python scripts/bili_cover.py <BV> <cover.jpg>` (dry run) then add `--go`. It re-sends every field unchanged except the cover, keeps dtime and 合集, and triggers a re-审核 (复核中). Don't edit title/desc this way unless needed — each edit re-queues review.

If the 合集 doesn't exist yet, the script creates it. A video can be in only one 合集.

**Proven recipe (verified 2026-06-20 — mirrored 70–77 in one go). Do it exactly this way:**
- **Drive it from a tiny Python script, NOT a raw shell command.** The Chinese `--desc` is
  multi-line; inlining it in bash mangles quoting/newlines. Use `subprocess.run([...])` with a
  **list of args** (no shell), one dict per video. (Template: a `JOBS=[dict(folder,dtime,title,
  tags,desc)]` loop that resolves paths, runs biliup, regexes the `bvid` out of stdout.)
- **Resolve the export path robustly** — it's `02 - Export/<NN - Full Name>.mov` (full project
  name). In Python: `max(glob('02 - Export/*.mov' + '*.MOV'), key=getsize)` after dropping any
  `*temp*` path. NEVER hand-type a short name; a space-truncated `ls`/`awk` *will* lie to you
  (that cost a failed first attempt: `Glacier.mov` ≠ `74 - Alaska Glacier.mov`).
- **Cover** — `02 - Export/thumbnail/thumbnail_bilibili.jpg`; for older videos find the source
  (`thumbnail.jpg`, or a PNG at the export root `<NN - Name> - thumbnail.png`) and run
  `export_for_platforms` on it first. Find it, don't assume.
- **Metadata source** — read `02 - Export/metadata_final.txt`: TITLE, the **Chinese** half of
  DESCRIPTION (everything before the `---` English separator), and TAGS. **If it's missing**
  (older already-published videos like 70), **fetch the live snippet from YouTube** via
  `YouTubeClient(svc).get_all_channel_videos()`, match the video, and mirror its title/desc/tags.
- **Compress the desc** to ~200–250 chars: keep the hook + the `📍 路线` list; DROP the English
  half, the leading `#hashtag` line, and "订阅/开小铃铛" (→ "点赞关注"). **Tags ≤10**, comma-separated;
  drop ones that are risky (long, apostrophes) if a submit ever 400s.
- **Scheduled `--dtime`** = 10-digit Unix ts, **≥4h ahead** and within ~15 days. Compute ET 14:00
  with `date -j -f "%Y-%m-%dT%H:%M:%S%z" "2026-06-21T14:00:00-0400" +%s` (summer = EDT `-0400`;
  winter = EST `-0500`). For a video whose YouTube is **already live**, mirror **public now**
  (omit `--dtime`); for the future-scheduled ones, match the YouTube `publishAt`.
- **Confirmed channel defaults (locked):** `--tid 250` (出行) · `--copyright 1` · `--no-reprint 1`
  · `--line txa` (US→B站, ~1.7 MB/s; a 3GB file ≈ 28 min). Run uploads **sequentially** (one
  Python loop), not many in parallel — parallel splits bandwidth and risks rate-control.
- **biliup canNOT edit or delete a 稿件** (only `login/renew/upload/append/show/list`). So
  **never re-upload a duplicate**: `biliup -u … list` first to check it isn't already mirrored,
  and if visibility/time needs changing after submit, the human does it in 创作中心. (A self-only
  `--is-only-self 1` test 稿 can't be flipped to public via CLI — delete it in the app and
  re-upload scheduled, which is what we did for 74.)
- **Verify** each: `biliup -u … show <BV>` → check `tid 250`, `is_only_self`, `dtime`, `cover`,
  `state_desc 审核中`. Login check / dup check: `biliup -u … list`. Cookie ~30d → `renew`.

**Schedule slot (creator, 2026-10-02):** one video per day, from 96 on. 96 goes out 10/5 and each next episode the following day (97 → 10/6, …). Use 09:00 creator-local (ET), which is 21:00 Beijing prime time. Before 96 the cadence was two a day (09:00 / 21:00). Keep the list of slots in `sessions/QUEUE.md`. Use the same time on YouTube (`publishAt`) and Bilibili (`--dtime`).

**Cadence update (creator, 2026-10-08):** from the episode after 99, long videos go out **every two days** at 09:00 ET (99 → 10/8, the next → 10/10, then 10/12, …), same time on both platforms. **Two Shorts per long video**, queued after the last already-scheduled Short, one a day at 15:00 ET (creator, 2026-10-08: 100's Shorts went to 10/18 and 10/19, after 99's 10/17). Set each Short's Related video once its long video is public. Cut them as open loops that send viewers to the long video (see edit-video-chat §2b item 11). Shorts scheduled before this change stay as they are.

**Run publish work as Orca workers (2026-10-17).** A publish job (final render → metadata → upload chain → verify) outlives a chat session, so dispatch it as an Orca orchestration worker (`orca skills get orchestration`), not an in-session subagent. Express the per-episode upload order as Task dependencies and wait on worker_done / escalations, instead of hand-written gate + log-watcher scripts. Each upload step script still exits non-zero when its id isn't recorded.

**Cadence update (creator, 2026-10-16):** from 108 on, **2 long videos a week: Monday and Thursday 09:00 ET** (108 → Mon 10/26, 109 → Thu 10/29, 110 → Mon 11/2, 111 → Thu 11/5, …), same instant on YouTube and Bilibili. Mind DST: 09:00 ET is 13:00 UTC until 11/1 and 14:00 UTC after. Shorts unchanged (queued one a day at 15:00 ET). **A Short never goes out before its long video** (creator, 2026-10-16): with 2 long videos a week but one Short a day, the Shorts queue catches up with the long videos (by about 115), so every upload_shorts.py floors its slots at the long video's own date (`FLOOR = max(FLOOR, long_at date)`; 15:00 ET is after the 09:00 premiere). When the queue is empty, the two Shorts go out on the long video's day and the next day.

## Step 7.9 — Clean up review renders
The 4K segment cache goes first, right after the master is checked, never after the upload (creator, 2026-12-07; on
12/06 two leftover ~30 GB caches filled the disk and killed a final render): `render --final` deletes
`/tmp/yt-editor/<project>/seg_3840` and `seg_1920` itself once the length matches; otherwise delete them by hand then.
Once both uploads are verified, delete this episode's review renders:
- `02 - Export/edit/preview.mp4`
- `02 - Export/edit/previews/`
- `/tmp/yt-editor/<project>/`

Keep the `.mov` master, the EDL and the thumbnails.

## Step 7.95 — Publish audit (mandatory; retro 2026-11-08 #4)
After 11/8's Codex uploads, 120 was missing its zh/en captions and English title, and nobody noticed. A chain that exits 0 is not proof the episode is done.
- **Run `venv/bin/python scripts/episode_audit.py <ep>` after every upload chain**, whichever agent ran it (Claude, Codex, an Orca worker). A RESUME/handoff file ends with "run `episode_audit.py --all` and fix every ✗".
- **Run it again before moving a project to the drive.** Move only on `READY FOR DRIVE`.
- **Fix every ✗.** `…` (waiting for the long to go public: Related video, comment, pin) clears through the Orca 「YouTube 发布后跟进」 automation. `?` means the item can't be seen through the API or state files, so check it in the browser and record it in `sessions/FOLLOWUPS.json`.
- It's read-only, about 55 quota units per episode (captions.list is 50), and never uses search.list. On `quotaExceeded` it prints `✗ API quota exhausted — re-run after 03:00 ET`; don't retry.
- `--json` gives machine output. `scripts/status.py` is the one-screen board for 「小弟在跑吗 / 进度？」.

## Step 8 — Self-evolving loop

After publishing, append a record to a **persistent packaging log** (a JSON/MD in `$REPO`):
`{title pattern, thumbnail formula, CTR, retention shape, impressions}`.

**Before packaging the next video**, read past records + pull recent analytics (youtube-manager
already has analytics modules — `src/analytics/`) and **bias title/thumbnail toward whatever
beat the channel's own baseline** (which hooks/power words/formulas won; face-hero vs
landmark-hero). A few days post-publish, pull the new video's CTR + retention curve, name the
earliest retention cliff with a probable cause, and write one concrete lesson back into the log.
The loop **proposes**; the human stays the gate. Human corrections during review also feed this
memory so the skill personalizes over time.

## Gotchas
- **YouTube Data API quota is 10,000 units/day** (resets 00:00 PT = 03:00 ET); no increase is
  requested (the audit form isn't worth it for a personal uploader). Budget before a batch:
  `videos.insert` measured at ~100 on 2026-09-29 (4 uploads + post-steps = 2,421 units; the docs
  still say 1,600, so check Cloud Console → Quotas when planning a big batch), `thumbnails.set` /
  `playlistItems.insert|update` / `videos.update` = 50, list calls = 1. Never bulk-reorder playlists via the API (50 per move);
  insert new items at the right position instead. Studio-only steps (location, related video)
  cost nothing. When `quotaExceeded` hits, finish the Bilibili side, write the remaining YouTube
  steps into the session state, and resume after the reset.

- **A failed YouTube upload can still leave a video behind (ep 104, 2026-10-15).** The resumable session creates
  the video resource at the start: a private video with the title and publishAt, `uploadStatus: uploaded`,
  duration `P0D`, `processingStatus: processing` forever. The uploader reports `error` with no `video_id`.
  After any failed upload, list the channel's uploads for the title. An item stuck at `P0D` an hour later is
  an incomplete upload, not the video. Re-upload, verify the new id, then delete the stuck one. Don't run a
  YouTube upload in parallel with biliup on a slow link: the shared bandwidth caused the timeouts.
- **Several publish agents on one slow link (105–107, 2026-10-15: ~2.8 GB/h):** upload the master as is (creator: 「不要转」,
  no re-encoded upload copy). Persist the resumable session URI (`req.resumable_uri` → a JSON file; on restart set it back
  and `req._in_error_state = True`) so a drop resumes the same video instead of leaving a P0D duplicate. Serialize across
  agents with a detached gate script (`nohup … & disown`): wait until the previous episode's `youtube_ids.json` has both
  `long` and `bili` and no upload process has run for a minute, then YouTube → Bilibili → captions/localization/合集/Shorts
  → verify → cleanup. Finish every non-upload step (SRT, metadata, Shorts) before the queue reaches you.
- **Bilibili cuts `--desc` at 250 characters** (biliup's APP 投稿 interface). It cuts silently, mid-sentence.
  Keep the B站 desc ≤ 250 chars, counted with Python `len`, and put credits before the comment question if space is tight.
  To fix one after submitting, re-send the full archive payload with a new `desc` (same approach as
  `scripts/bili_cover.py`, which keeps dtime, cover and tags; it goes back to 审核中).
- **Never touch `01 - Unedited/`.** **Never delete the source** (`cleanup=False`).
- **Verify before destroying**: never delete/rename an export until confirmed correct & intact.
- This ffmpeg has **no `drawtext`** — label-free contact sheets, order by filename.
- Source is often **4K**; extract finalists at `-q:v 1`, reject blurry frames.
- Captions need the **`youtube.force-ssl`** scope; handle **409** (existing track) via update.
- **No duplicate hashtags**: the DESCRIPTION already starts with the hashtag line — push it
  **as-is**, don't also prepend `hashtags` (that doubles the line). If metadata changes after
  upload, **re-push the live description** (videos.update snippet) — the uploaded copy is stale.
- **Names**: don't write the creators' names / no by-name self-intro in descriptions or captions.
- **Transient TLS / SSL upload failures.** On some networks (corporate proxy / VPN doing TLS
  inspection) an upload can die mid-chunk or on a post-step with `SSL: CERTIFICATE_VERIFY_FAILED
  … self signed certificate in certificate chain`. The uploader now treats SSL errors as
  **recoverable** (retries chunks) and wraps the post-upload steps (recording details, thumbnail,
  playlist) in retries — and it records `video_id` the instant the video lands, so a later flaky
  step can't hide it. **Recovery if a publish still ends `error`/`completed`-with-`warnings`:** the
  video is very likely **already live** — DO NOT re-upload (that dupes it). First list the channel's
  recent uploads to find it by title, grab its id, then finish only the missing steps via API
  (`videos().update` snippet for title/desc, `thumbnails().set`, `playlistItems().insert`) with a
  small retry loop. A `maxres`/custom thumbnail absent + not-in-playlist tells you what still needs doing.
- **macOS has no `timeout(1)`** by default — don't wrap commands in `timeout`; run long jobs as
  background tasks instead. (`gtimeout` exists only if coreutils is installed.)
- **A "video N" export may cover more than day N.** Watch the frames/transcript before trusting the
  folder name for the title — e.g. a "USVI 1" cut spanned two days; don't claim a day-count (or
  "攻略") the footage doesn't support. Confirm scope from content, not the filename.
- Keep this skill **free of personal info** so it can ship with the repo.

- **Full schedule = not the uploads playlist (2026-11-11).** `playlistItems` on the uploads playlist silently missed 5 scheduled private Shorts (Austin/Texas/Death Valley backfill, 11/11–11/15), so a reshuffle based on it double-booked days. Before moving any `publishAt`, also run `search.list(forMine=True, type="video")` (or check Studio's Content tab sorted by date) and build the calendar from both. Never move scheduled times without that full list; he likes one Short per day.
- **Register follow-ups (11/15):** chains before ep125pub never added the episode to `sessions/FOLLOWUPS.json`, so 124 had no pinned comment / Related-video follow-up queued. Chains copied from `ep125pub` run `register_followups.py` after the final verify; for older chains, add the entry by hand.
- **Related video only links to PUBLIC longs.** Studio's picker lists public videos only, so a Short whose long is still scheduled can't be linked yet; the daily 「YouTube 发布后跟进」 automation sets it on the long's publish day (`scripts/post_publish_followups.py`). Keep every Short's long in `sessions/FOLLOWUPS.json`.

## Manual to-dos checklist (always)

Anything the APIs can't do goes into `sessions/MANUAL_TODO.md` (local, gitignored) as a new section
at the top for this episode, with checkboxes and clickable links: Studio location string,
Test & compare thumbnail/title variants (once public), Bilibili 审核/live check, and anything else
left for the creator. Never leave these only in the chat reply.

- **Title length (2026-10-15 research):** YouTube allows 100 characters, but phones show only ~40–50 width units on Home (~50–60 in search; no official figure). A Chinese character counts 2 units, so **the place name + hook must fit in the first ~20 Chinese characters**, and the whole title should stay ≤ ~70 units. Don't spend the visible part on an English duplicate ("墨西哥城 Mexico City：" burns half of it) — English goes in the localization. Secondary keywords go after 「｜」 (search only). Check every candidate with `python -m src.editor.title_check "<title>" …` (shows the phone-visible part).

## Growth decisions from the 2026-10-15 analytics review (creator approved: 「少做/停掉的 听你的」「你说的那几条我都同意」)
Report: `sessions/research/2026-10-15/analytics.md` (private). These override older lines in this file where they conflict.
- **Playlists:** series playlists (加州, 美东, 墨西哥, …) hold **long videos only**. Every Short goes to **「短视频 | Shorts」 `PLLqVh7Q9mERY`** (playlist views watch longest, so keep series lists clean for binge-watching).
- **A/B (Test & Compare): one test at a time, not every episode.** Only on an episode that gets a Home push (Studio Reach: impressions climbing) or on the old search earners. Log every result in `sessions/growth/experiments.md` (100 and 113 both ended "no clear winner", 54.6/45.4 and 55.9/44.1).
- **End screens: keep, but only apply the standard template** ("1 video, 1 subscribe") — no per-episode hand-building. The in-video outro keeps its empty lower-right area.
- **Pinned comments: stop pinning question comments** (22 pinned, 0 replies). No pinned comment is needed.
- **English:** keep the English localization (title + description) and the English .srt — cheap and harmless (creator: 「英文的文字内容还是可以放在简介里面」). No further English work.
- **Language field:** Chinese videos must have `defaultAudioLanguage: zh-CN` (and defaultLanguage zh-CN). 56 old videos had en-US; 28 fixed on 10/15 as an experiment (`sessions/research/2026-10-15/raw/lang_experiment.json`, check 11/12; if search+suggested improve, fix the other 28).
- **Shorts gate:** open-loop Shorts must reach ≥ 5 Related-video clicks per 1k Short views (now 0.3). Check 10/25 and 11/1; if both miss, go to 1 Short per episode (the best "why/fact" moment).
