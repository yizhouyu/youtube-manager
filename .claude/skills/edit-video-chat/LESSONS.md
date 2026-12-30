# Editing lessons (read before every edit; append after every video)

Hard-won notes from real edits. Each line is something that went wrong or slow once. Keep them
concrete; prune ones that the code now enforces. Newest learnings go at the bottom of each section.

## Workflow & collaboration

- **Kick off in parallel the moment footage arrives:** raw-footage player (for the creator to
  preview the trip — NOT to audit the cut), transcription, contact sheets, music, thumbnails.
  None of them depend on the cut. Thumbnails in particular: start from raw frames graded with the
  EDL's grade.
- **Use subagents for independent work** (page UI, music sourcing, research, QA, publishing), but
  keep ONE writer per file. When a reviewer is editing `edl.json`, route new creator requests to
  that reviewer instead of editing concurrently; always reload the EDL right before writing.
- **The creator reviews mid-stream and fires many small corrections.** Apply each immediately
  (EDL + glossary + re-render), acknowledge in one line, and turn recurring ones into rules here
  or in the creator's preferences.
- **Mandatory multi-round QA before the creator sees a cut:** a reviewer agent watches dense frame
  sheets of the render, "listens" by re-transcribing the rendered audio and diffing against
  `captions.srt`, measures loudness over time, AND watches the raw footage to restore missed
  moments. Iterate editor ↔ reviewer until it says "no further issues". In practice each round
  found real bugs (misaligned captions, speech cut by a fade, jump-cut mid-word, a renderer bug).
- **Agents hit rate limits mid-task.** Before resuming, diff `edl.json` against the pre-round backup
  in `edit/history/` to see what was already done; resume the same agent with that summary.
- **Push often** (feature branch, merge finished work to main). A long session is otherwise one
  crash away from losing work.
- **As soon as the upload is done, delete `edit/preview.mp4` and `/tmp/yt-editor/<project>`**
  (20+ GB of cached segments) — the master and the EDL are the source of truth.
- **Two ASR models at once thrash a 16 GB Mac** (swap filled; 1 clip/min instead of 1 s/clip when
  two episodes transcribed in parallel). Check `sysctl vm.swapusage` / other `src.editor.transcribe`
  processes first; queue behind the other episode instead of competing.
- **Shared scratchpad:** parallel agents of one session share the scratchpad dir — put your files in
  a per-episode subfolder (`scratchpad/ep84/…`) so logs/frames don't collide.
- **Filming permissions, answered by the creator (don't re-ask):**
  - Outdoor scenery on Native land (tour areas, pueblos) is OK.
  - Tour guides agreed to be filmed, so keep their faces.
  - A two-person, no-drone crew needs no national-park permit.
  - **Bystanders are normal in a vlog; don't cut for "privacy" (creator, 2026-09-28).** Strangers,
    passers-by, police or ambulance scenes and kids in the background all stay if the moment is fun or
    interesting. Don't cut too much. Only real private info stays out: personal names, codes, phone
    or reservation numbers, addresses. Eps 88, 89, 91 and 92 over-cut on this; the 92 police scene
    should have stayed.
- **Next-episode teasers only within the same trip** (creator, review of 83). The last episode of a trip must not tease a different trip, e.g. Alaska → New Mexico. Point to that region's playlist/合集 instead ("全系列都在合集里") or just say thanks + subscribe.
- **Length is not a constraint (creator, 2026-09-28).** Up to ~20 min is fine, and 7 min is "not
  long". Don't drop good, fun or informative moments to hit a runtime. The retention rules (2b) are
  about pacing: trim dead air, timelapse the dull stretches, change something every <60 s. They are
  not about removing content. When unsure, keep the moment and tighten around it. His own words
  on pacing: "别一个一个同样的镜头放太久". Cap *static, unchanging* shots (a few seconds each). A
  shot with change in it (movement, action, reaction, talk, a reveal) may run longer.
  Car-window scenery (driving past things) reads slow at 1×, even when it's pretty. Use 2–4× or
  keep it to a few seconds (creator, review of 83).
- **Batch cost is mostly fixed, not per raw minute.** Rough-cut cost by episode:
  - 85: ~30% of the 5-hour window, starting from scratch.
  - 86–89: 11–15% each, where the prompt said "reuse the previous episode's build script and
    features, targeted reviewer frames, ≤3 QA rounds, aim ≤15–20%".
  - Always chain each episode from the previous one's `edit/` folder.
- **A comparison cut is a creative experiment, not a revision of the first cut.** Render it from a
  separate alternate EDL in an isolated staging project, leave the original EDL/master/assets alone,
  and hand the creator its own 4K master + SRT + EDL. `scripts/render_variant.py` is the standard
  path; a 1080p file is only an internal QA proxy when the requested deliverable is 4K. Preflight
  the master, EDL, SRT, manifest and version-scoped asset directory before rendering; the manifest
  must point only to files actually delivered. Verify by re-opening the delivered EDL and checking
  its references, and test overwrite refusal without touching a real project.
- **Choose long episode vs Short before cutting.** Use the raw material's available story, speech,
  and visual variety — not a default vlog duration. A short, narration-free visual day may be a
  deliberate 90–180 s 16:9 micro-documentary plus a Short, rather than padded into a long episode.
- **Generated music/TTS/illustrative transitions can add authorship without falsifying a trip.** Keep
  the real footage as evidence; use generated media only as a labeled editorial layer, test TTS
  personality on one line first, and do not bypass a media tool's interactive-consent gate.
- **No source narration does not automatically mean “no voiceover.”** Follow the creator's latest
  explicit direction and let later corrections supersede earlier notes. Princeton (101) was first
  described as intentionally without narration, then the creator clarified “101 needs narration”
  and asked for location-specific, informative coverage. For observational work, let image and
  natural sound lead; when informative narration is requested, use verified facts matched to the
  visible place—not generic poetic prose—and preserve the selected script, voice, audio and sources.
- **Informative narration must be geographically and visually anchored.** When requested, explain
  the actual place on screen with verified history/context, then return to the filmed experience;
  avoid mood-only AI prose that could fit any city. Fact-check each line, align it to the relevant
  footage, and retain the script, sources and exact audio settings as project assets for later edits.

- **A camera with an unset clock (DJI Osmo Pocket 3 on the July 2026 California trip, eps 102–104):** every
  filename and `creation_time` says 2001-01-09…11. Clip numbers and clock deltas were still monotonic, so camera
  days mapped 1:1 onto trip days (checked against signs, speech like "今天是七月四号", and the Notion plan); the
  time of day was ~1¾ h off (sunset). Keep the filenames, record the mapping in each HANDOFF, use no clock tags.
  The Pocket 3 has no GPS unless paired with the phone app: random doubles in the `dbgi` debug stream look like
  coordinates but aren't.
- **Split one trip across parallel episode directors with `fork` agents** (102–104): the director sorts the clips,
  stages scan + ASR once for all, writes the mapping, then forks one director per later episode with exact clip
  ranges, music pools (no overlap) and "no commits, report code changes". Forks can't spawn sub-agents, so run the
  independent art-director check from the parent afterwards (it overturned 103's pick).

- **Five parallel directors on one trip (Texas 108–112, 2026-10-07).** What worked:
  - The master sorts the clips into days and places, using GPSU and GPS fixes. The GoPro date was exactly one day behind.
  - It stages scan + ASR once in a symlinked folder, moves the clips into the projects, writes one trip brief (`sessions/texas_brief.md`) and fetches disjoint music pools (`sessions/texas_music.md`).
  - Each director gets a short prompt pointing at the brief.

  What hurt:
  - All five hit the usage limit at once. Resume with SendMessage; it keeps their context. The C0–C14 checkpoints are the fallback.
  - The ASR lock queued for 45–90 min. Request word-level dumps for all speech clips once, at the start.
  - WebSearch's shared budget ran out (WebFetch on known official pages still works).
  - Directors' "round 2" was often a self-review. Run an independent strong-model QA on every episode before review.
- **Sonnet reviewers miss things** (111 round 1): QA judgment stays on the strongest model.

- **ffmpeg 9 (Homebrew upgraded it mid-session on 2026-10-08) broke two things.** `-filter_complex_script` is gone (use `-/filter_complex <file>`). Decoding with `-noautorotate` now copies the display matrix into the output, so players rotated DJI segments again; the renderer strips `DISPLAYMATRIX` side data. Run `scripts/test_*.py` after any ffmpeg upgrade. Installs that pull in brew dependents can upgrade shared tools: use `HOMEBREW_NO_AUTO_UPDATE=1`, and prefer isolated venvs.

- **Copyright triage for a whole raw folder in one Demucs pass (127, 2026-11-09).** Concatenate every clip's audio
  (1 s gaps, keep an offsets json), run `htdemucs --two-stems vocals` once (10 min of audio ≈ 1 min), then read each
  clip's vocal and instrumental stem RMS. Indoors an instrumental stem at about −28 dBFS or louder was always shop/mall
  music; street clips sat at −30…−42. Cut each clip's voice stem from the same run into `edit/stems/` for `audio_src`.
  Whisper on the stems without VAD prints its classic hallucinations (「优优独播剧场」「请不吝点赞」) on near-silent stems: that
  means silence, not lyrics.
- **A sign in the frame settles which branch it was (127).** Research could only say "one of two Shanghai Costcos"; a
  parking notice in the first clip read 「浦东开市客」. Read the first frames of a store visit for the branch name before
  asking the creator.
- **`scan` used to crash on a broken 1 KB clip** (DJI stub with duration N/A). It now writes a black placeholder sheet
  and `dur 0`; skip such clips everywhere else too.

- **Seven directors on one trip share one heavy-job lock (Guatemala 131–137, 2026-12-04).** A queued `render --preview`
  waited behind five other renders/Demucs jobs (load average ~30; even `glob` + `json.dump` took minutes). Queue the
  preview as soon as the EDL lints clean, then do covers, Shorts specs, clip_index and HANDOFF while it waits; rebuild
  the EDL freely before the lock is granted (the renderer reads it when it starts).

## Speech → subtitles

- **Model choice matters more than prompt tricks.** Qwen3-ASR-1.7B (MLX) with a `--context` list of
  proper nouns beat whisper large-v3 clearly on Mandarin + English names: right place/dish names,
  Simplified output, empty output on silent underwater clips (whisper hallucinated broadcaster
  sign-offs like "请不吝点赞 订阅 转发"). Always pass context (from the itinerary, signs, menus).
  Periodically check for a newer model and benchmark on 5–6 real clips before switching.
- **Put the creator's itinerary / notes into `asr_context.txt` first** — it's the best source of
  proper nouns (boat names, dishes, restaurants, animals seen).
- **Never show the creator un-proofread ASR** — not in the player, not anywhere. The footage player
  shows captions only after `captions_clean --mark-proofread`, i.e. after the agent has read every
  transcript and filled `glossary.json`.
- **Homophones the ASR gets wrong are often the words that matter most:** pet nicknames
  (社牛玳瑁 → 戴帽/代冒/单猫), animals (小驴子 → 小鱼子), place names (Junction → Junkers,
  Trunk Bay → Trunkville, Salt Pond → South Palm), dishes (Kallaloo → Colorful Soup). Cross-check
  against frames and the scene before trusting a line; when two models disagree and the frame
  doesn't settle it, drop the line.
- **ASR invents lines in noisy/silent audio** ("这里都非常多人", "不怕他", "那是泰国" were never said).
  Glossary value `""` drops a known phantom line everywhere.
- **Don't "tidy" by merging adjacent ASR fragments into a sentence** — the extra fragment may be
  phantom ("它们已经走了" + "有点可惜" — the second was never said). Keep only what's clearly
  audible; when polishing a line, never add words the speaker didn't say.
- **Chinese lines get split into crumbs** ("可以来看一 | 看"). Merge ≤3-char / <0.25 s fragments into
  neighbours when contiguous (transcribe.py does this).
- **Food names: use the creator's preferred spelling consistently** (e.g. "Pâté" for both saltfish
  and beef, "Kallaloo soup" not "Kallaloo", "Jerk Duck"). Verify the dish by looking at the frame
  and a web search; never guess.
- Subtitles on screen < 0.7 s are unreadable — merge or extend. Lines hanging 5 s after speech ends
  look broken — trim to the speech.
- **Cross-check with a second model on the lines you keep** (whisper large-v3 with a proper-noun
  prompt, in the background): on ep 84 it fixed "George's grandsons"→Girard's, "erection ball"→
  wrecking ball, "meatwork"→beadwork, and exposed Qwen phantoms ("有 hold 有收藏的", "五块钱…").
- **Glossary keys are plain substring replacements, applied in insertion order** (ep 89: a lone `"的": ""` key stripped every 的 from every line). Short keys ("Oh",
  "there", "看") silently corrupt other lines ("Oh awesome" → " awesome", "看一看" → "一"). Use whole-line
  keys only, longer keys first; re-read every cleaned transcript after editing the glossary (ep 85).
- **A line both models agree on is not a phantom just because it's garbled in one of them** — ep 85's
  glossary dropped "就把这里开放给大家看" and the cut then clipped it mid-word; round-2 QA restored it.
- **Word-level timings already exist; use them when re-timing.** `transcribe.py` calls Qwen3-ASR with
  `return_timestamps=True` (its forced aligner gives per-word start/end) but keeps only grouped SRT lines.
  To re-time a caption, place a skip or split a line at a word boundary, re-run `transcribe()` with
  `return_timestamps=True` on that span (under the ASR lock) instead of guessing from line cues. The
  same data can drive word-by-word Shorts captions (idea from Deedy Das's video-workflow post, LinkedIn
  2026-09: https://lnkd.in/p/g34Cz6pf).

- **Qwen word timestamps (`return_timestamps=True`) make retake/stumble cuts one-step** (108, 112). Since 2026-10-08 `transcribe` saves them to `scan/words/<clip>.json`; `python -m src.editor.words "<project>" <clip> [phrase]` lists words or finds a phrase's span. Cut on word boundaries, then test-join and re-transcribe. Inside a repeated word pair (摆社团摆摊) only one of five candidate joins read clean.
- **whisper large-v3 loops on long music-only stretches** of a mix, and so does whisper-cli with a long `--prompt` on a whole-episode file. For QA re-transcription use per-shot or talk-segment cuts, `-mc 0` and no prompt.
- **都/就-type single-character flips between models:** decide on tight snippets with both models plus the onset sound.
- **Qwen echoes the `--context` list on near-silent stems and music clips** (GX013225 came back as the whole list; 110 stems as 「鸵鸟斑马鸸鹋…」). Drop lines made only of context words.

- **Tool scouting 2026-10-08** (`sessions/research/2026-10-08/tools.md`):
  - **Adopt:** RIFE slow-mo (`src.editor.interp`; SSIM 0.967 vs 0.902 for plain frame repeat). MOSS-Transcribe-Diarize as the second ASR, in place of whisper. vhs for terminal recordings, rendered on an idle machine.
  - **Rejected:** FireRedASR2, SenseVoice, PySceneDetect on raw GoPro takes, auto-editor (it cuts captioned speech), DeepFilterNet (denoised wind still isn't transcribable). Real-ESRGAN only rarely.
  - **whisper large-v3 silently drops words** (「三个 learning center」 vanished). Its low raw error rate flatters it, so it's a weak cross-check.

- **Check zoo, sanctuary and safari animal names against the official roster** (102: ASR heard 「Buraku」 for Barafu and 「Cora」 for Caipora). Guides' numbers too (102: the cheetah's "72 mph in 10 s" came from one ASR pass only).
- **One loud word at a shot's start can make dialogue levelling bury the quiet sentence after it** (102: a shouted "Cheetahs!" hid her line). Re-transcribing the rendered mix catches it. Trim the shout, or split the shot.

- **A stale `--context` bends lines and fills music clips (127).** The first ASR run used a context with 「山姆会员店」:
  five store-music clips came back as the context string, and 「这里是KFC和炸鸡」 (a KFC-uniform costume next to someone
  dressed as fried chicken) came out as 「KFC和山姆会员店」. Re-run with a context built from the frames before proofreading.
  Single-word disagreements (本期/一起, 就/又, 已关/已经关了) were settled by a three-model vote: Qwen, whisper large-v3
  and the MOSS `xcheck` on the preview.
  **就 vs 又: judge by meaning, not by the models (creator, 2026-12-06).** ASR keeps hearing his 「就」 as 「又」, and a
  second model often agrees, so a vote doesn't settle it. 「又」 means something is done *again* (he did it before and
  now repeats it: 「我们又回到了这个拱门」 after an earlier visit, 「又等了半个小时」 after already queueing); 「就」 is
  one-off (「这里就是」「现在就到了」「背后就是火山」). Most of his are 「就」: before review, read every 「又」 in the captions
  and change it to 「就」 unless the sentence really means "again".
- **MOSS `--hotwords` echoes the list too (124 C11, 2026-11-10).** In a short or music-heavy preview segment (2:27, 7:09),
  `xcheck preview --hotwords "南京东路,…"` returned the hotword list in order instead of the speech (TER 140–200 %). The
  long segments also had `13 90 13 90`-style timestamp debris inside the text. A run of hotwords, or digits in pairs,
  means an echo, not a caption error. Re-run that span with `clips CLIP:IN:OUT` and no hotwords before acting on it.
- **Two loudspeakers at once (124 0151).** Qwen heard one loop (「…禁止放飞无人机」, the PA) and whisper heard only the
  other (「不要停留，不要拍照」, a staff megaphone). MOSS labelled two speakers and had both. When two models disagree
  completely on a PA or announcement, check for overlapping sources with MOSS before calling either one wrong.
- **Look for speech with NO caption, not only wrong captions (126 C11, 2026-11-10).** After C7 and the panel round, a
  Demucs vocal stem of the whole mix + whisper large-v3 (`--vad`) still found 5 bits of his voice playing uncaptioned: a
  restart lead-in at the head of a kept shot (「现在这里看到了」 → 「这里上面真的写的是…」), a short line he says about a
  visible stall, two unclear lines (both models unsure) and a 0.6 s tail fragment. Diffing caption→ASR misses them; diff
  ASR→captions too (every whisper segment that overlaps no caption). Then: caption it if it's his and clear, trim the
  shot if it's a restart or unclear, leave it if a stranger. 19 min of mix: Demucs ~2 min + whisper ~4 min, one lock.
- **Drop his filler 「这个」 from captions wherever the meaning survives (creator, 124 审片 2026-11-10: 「我有一个通病，
  就是喜欢写这个、说这个」).** 「南京东路步行街的这个牌子」 → 「南京东路步行街的牌子」, 「在这个国内生活」 → 「在国内生活」,
  「穿这个马路」 → 「穿马路」. Keep it where it is the real demonstrative (「这个叫什么」, 「这边这个明星」). Do it in every
  episode's caption pass (C7), not only where he points. Where the cut is clean, take it out of the audio too (a ~0.3 s
  skip between 的 and the noun, test-joined and re-transcribed).
- **A number stays whole on one line (124, 2026-11-10):** 「10块钱」, never 「…10块」 | 「钱…」 across two cues. When a
  vendor's chant or a price is the point of the shot and he asks for it, caption it (「冰箱贴，10块钱，10块钱」), even
  though background speakers are normally uncaptioned.

- **Phrase-anchored captions from `scan/words` (131).** Writing each caption as `cap(clip, first_words, last_words, text)`
  that looks up word times made a 66-shot first cut fast, with two traps: take *minimal* spans (a phrase like
  「坐下来等了」 also matches inside 「我们又等了坐下来等了」 starting earlier), and search the end phrase only *after* the
  start (「狮子」「火山」 occur several times in one clip). Then clamp each caption's end to 40 ms before the next one,
  or lint reports every pair as overlapping.

## Picking and cutting shots

- **When he isn't talking, he is usually filming something on purpose (creator, 124 审片 2026-11-10: 「有时候我们不说话的
  时候就是在拍这个风景…我是在拍这个上面的冰箱贴」).** A quiet 2–4 s stretch where the camera dwells on or tilts to a
  subject (a wall of fridge magnets, a shop's food video, a stall, a restaurant front) is a shot, not dead air. In the
  rough cut and the raw-restore pass, keep these quiet looks more often; cut only the walking-only gaps. On 124 he
  restored six of them in one pass (lululemon front, the 上海冰箱贴 stall, a shop's food video, a bread shop's chant, the
  magnets up top, more of the ice-cream show).
- **Family off camera: sweep frame by frame, past his markers (124, 2026-11-10).** He marked his mother entering a Nanjing
  Road shot at 17.6–20.8 s; a 0.2 s sweep found her from 10.0 s (small, walking past, then standing waiting) to 20.4 s.
  Cover the whole visible span plus a margin with B-roll from neighbouring clips (`broll`; the speech runs on), then
  sweep every raw clip at 1 fps with reference crops of her clothes and zoom on candidates at 0.2 s. That found one more:
  a sleeve at the corner of an overhead dinner shot, fixed with a static `zoom` (1.13, x=1) that crops that corner.
  Check the rendered preview at 0.2 s over each fix.
- **Check his on-camera "corrections" before putting them on screen (124 #16).** He asked for a 口误 note saying 东方明珠
  is one of the 三件套; sources (新民周刊, 澎湃) say the 三件套 are 金茂 / 环球金融中心 / 上海中心 only, so his original line
  was right. Don't add a note that states a wrong fact; reply with the sources and let him decide.

- **Use a fraction of the footage, by taste.** Drop silent + repetitive clips (sand-only underwater,
  lens covered by a finger, near-duplicate passes). Not every clip needs to appear.
- **Keep short "showing" shots** where the camera clearly shows something (a trail sign, a stamp,
  a menu, an animal) even at 2–3 s — give them an editor's note caption (`kind: "note"`).
- **Note captions have no audio to check against** — verify across several frames. A "second
  stingray" was actually a small fish following the ray. Stay generic when unsure.
- **Repeated subject → keep only distinctive takes** (e.g. many stingray passes: keep two-together,
  approaching, person-waving-next-to-it; ~20 s total for the stretch).
- **People on camera:** keep more of them facing the lens together (e.g. underwater peace signs);
  above-water close-ups with really messy wet hair are out — err strict: when in doubt, cut it.
- **Keep the full arc of an action** (fishing: bite → reeling → landing → showing the catch →
  release), trimming only dead waits — the process is the story; skip tighten on those shots.
- **Translate foreign-language speech in the subtitles** (crew/locals speaking English → Chinese
  subtitle of what they said), and turn creator facts into note captions ("太小了，放生").
- **Tighten speech, but not visual pauses.** VAD-based `tighten` shrinks pauses and cuts fillers;
  disable it (`skip_on: false`) on pans, animals, scenery — the pause is the content. Check every
  jump cut doesn't land mid-word (a reviewer caught one).
- **Fades eat speech** — check the last words of a shot aren't under a `fade_out`.
- **B-roll over talking** when the frame is boring (food close-up, parking lot) — show what the
  speaker describes (the underwater trail signs while explaining the trail).
- **Long process footage (filleting, cooking, driving) → timelapse it** (`speed: 4`, music + a
  note caption) instead of cutting it out or letting it drag.
- **Tiny animals: arrow or zoom, located on real 4K frames.** `marks` draws a labelled arrow;
  guessed positions are wrong (an orca "at the right edge" was mid-frame). Animals move — use short
  mark windows. There are usually MORE of them than a contact sheet shows; look carefully.
- **Ken Burns on distant subjects** the speaker refers to (a donkey 30 m away, cruise ships):
  locate the subject's x/y on a real frame, push to ~1.8–1.9×, verify it stays in frame.
- **Match transition style to the video's tone.** Cartoon sunburst cards + boing sfx worked for a
  light beach/food episode but read as childish on a nature/adventure episode — there, use an
  overlay chapter title on the next shot (`title` on the shot: white text + thin yellow rule), no sfx.
  Default to the overlay title; use cartoon cards only for playful content.
- **Time cards for jumps** ("一小时后……", "第二天……") with a light sfx. Never use copyrighted meme
  clips (Content ID); original cards look just as good.
- Note captions are `{"kind": "note"}` with plain text — never a marker character in the text
  itself (a "※" prefix once rendered literally on screen).
- Don't use internal jargon in shot `note`s — they're the creator-facing card titles.
- **Decide folder boundaries from the footage, not the plan** (camera clock is ET in the 202512
  batch, MT+2 h — daylight in the frames confirms it). Ep 84's "Santa Fe" day also held Bandelier;
  keeping it made the episode's strongest ending + thumbnail. Moving raw clips between projects is
  irreversible-ish: the auto-mode classifier blocks it — leave it to the creator and say so.
- **Card shots (clip "") draw no subtitles/overlays** — put text for map/end cards into the image.
- **A landmark that's only on screen for ~1 s** (the Rio Grande Gorge Bridge in a quick pan) can still
  carry the hook and its payoff: freeze its best frame (card.image, same grade) with the question baked
  in for the hook, and a labelled freeze-frame answer at the end.
- **Sites with photo rules:** Taos Pueblo allows photos for personal use only (commercial use needs
  approval/fees; residents only with permission; no photos inside the chapel). Keep identifiable
  residents out, and list the rule as an open question for the creator (ep 85).
- **The plan is not the record:** ep 87's "Chaco" day opened at Aztec Ruins NM (sign in the first clip), an outlier
  in the same UNESCO listing — it became its own section. Read the first frames of the day before trusting the plan.
- **The plan is not the record (again, ep 88):** the 12/18 plan's Valley of Fires lava field was never filmed; a roadside Trinity Site
  marker was. Don't build a section (or a music cue) from the plan — the "lava" music pick became the cold-open track instead.
- **The plan is not the record (ep 89):** the planned Anapra Road border wall was never filmed. The border part was Chamizal NM + the border highway, and the day ended with a 2:26 PM arrival for the 2:30 last cave entry, not the planned 1:15 slot. Transcripts and signs name the real places; ask the research agent about the ones the plan didn't list.
- **A riddle hook needs a readable answer:** the upside-down Mirror Lake sign was ~110 px in a black 4K frame. The answer became a freeze card with the real 4K crop, plus the same crop flipped vertically (倒影示意). Punching in to 5× on the hook shot made the question readable. Locate tiny far subjects (the Juárez X, ~50 px) on 4K frames and put the zoom focal point ON the subject: with the renderer's zoom it then stays at the same frame fraction, so the arrow position = the subject's raw position.
- **The plan is not the record (ep 90):** the UFO Museum, Los Pollos Hermanos and the Sandia tram were never filmed; a Taiwanese lunch, a road-sign wall and El Paisa were. Research only what's on camera.
- **Don't zoom to "prove" a line the frame can't show** (ep 90: "路灯里面是外星人头" — even the 4K globe was ~60 px and unreadable). Cut the line instead of a punch-in on nothing.
- ~~Kids at the frame edge slip past QA (ep 92):~~ superseded 2026-09-28: bystanders/kids in frame are fine (see "Bystanders are normal").
- **Arrows on a panning handheld shot drift off the subject** (a cow on ep 87 moved .48→.44 in 2.5 s): prefer a
  punch-in (`zoom` from ≥1.3) that keeps the subject near the focal point, or keep mark windows ≤ 1.5 s.
- **Reviewers flag silent `note` captions as "missing VO"** (ep 91 r1 called the hook notes blocking). Tell the reviewer up front that `kind: note` lines are intentional silent captions.
- ~~Check restored/added shots for strangers yourself~~ superseded 2026-09-28: bystanders/kids in frame are fine (see "Bystanders are normal").

- **The plan is not the record (ep 94):** 12/24 had one GoPro clip (the San Diego departure); Cabazon, the outlets, Indian Canyon, Skull Rock, Keys View, "Transmission" (actually near Joshua Tree town, not Palm Springs) and any night sky were never filmed. The best story was an unplanned moment (a cholla segment clinging to his shoe). Also: when the plan's restaurant name can't be verified by research, look for text in the frames — the placemat named it (SUN NONG DAN).
- **Qwen3-ASR echoes the `--context` list on silent clips** (ep 94: a 5 s driving clip came back as 26 "lines" of the proper-noun list). Treat any transcript that reads like the context string as empty.
- **`tighten` can leave a talking shot with `skip_on: false` plus stale spans, and it times long ASR cues, not words** (ep 95: "它俩打架了" sat 3.4 s before the words over a silent chase). On long animal/visual shots re-time captions from a word-level re-transcription, and after any manual skip check the next caption's first word isn't inside the skip (a 3.2–9.1 skip ate "说是").
- **The plan is not the record (ep 96):** the Santa Monica Mountains stamps, El Matador and Pita 'Bu (closed on Saturdays) were never filmed; Westward Beach, Santa Monica Place and the Santa Monica Pier were. A shot that "proves" a hook (a tiny surfer's wipeout) can be unreadable at 1080p even at a 2.4× punch-in: swap the hook beat for one that reads at a glance (a dog racing a man) and put an arrow on the subject before the caption.
- **The plan is not the record (ep 97):** Whiteface, the horse show, the ski jumps, the parade, the concert and Rainbow Falls were never filmed. A park warden's "…Rainbow Falls" in the footage is not proof they went there: ask, and label inferred trail routes 路线示意.
- **A name on a sign in the shot counts as verified (ep 97):** QA round 1 removed "Emma's" from a storefront title although the sign fills that very frame. Restaurant/shop names are out only when no sign, menu or speech shows them.
- **Map numbers must be sourced, not measured on a guessed route (ep 97):** the OSM length of an inferred trail ("单程约 7 公里") was replaced with research's "往返约 16 公里".
- **`broll.at` is measured before the shot's skips** (ep 96: a 1.47 s skip earlier in the shot pushed a plane cut-away onto the wrong sentence). Add the skipped seconds that precede the target word, or put the B-roll before any skip.

- **whisper-cli `-l zh` translates English speech into Chinese** (ep 99: the farm-window dialogue came back as "你需要箱子吗?"). For English lines, re-run the segment with `-l en` before trusting or dropping them.
- **Unlisted tracks in `~/Movies/yt-music-library/`** (a file with no INDEX row) may be leftovers from another agent. Check the parallel episodes' `edit/music/` folders; if nobody uses it, vocal-check it and add the INDEX row (ep 99 used Open and Closed + Cued For Liftoff this way when 5 fresh tracks weren't enough for a 13-min cut).

- **A place name in the ASR context list can overwrite a sign in the frame (ep 100):** "这里还有 Lalibela" was really "Lululemon": the dinner restaurant was in `--context`, so Qwen snapped to it; whisper and the 4K frame (a lululemon sign) disagreed. When a context word appears where the scene doesn't fit, check the frame and the second model before captioning it.

- **Overpass can be down for hours (2026-10-01: 406/timeouts on every mirror at first).** Fallbacks that worked for
  route maps: NPS park boundaries from the NPS Land Resources Division ArcGIS FeatureServer (layer 2,
  `where=UNIT_CODE='SEQU'`, GeoJSON), US county outlines, USGS 3DEP hillshade + EPQS elevations, OSRM road geometry;
  the kumi.systems Overpass mirror answered later in the day. Label straight legs 示意.
- **DJI Pocket 3 clips can carry a −180° display matrix the renderer ignores** (104: 0462 upside down): check
  `ffprobe -show_entries stream_side_data=rotation` and fix with an `hflip,vflip` grade.
  Since 2026-10-02 the EDL takes `"noautorotate": [clip, …]`: those clips are decoded as stored (shots, B-roll, clip
  pips). Use it for DJI clips tagged rotate 90/−90/180 whose stored frame is upright (the Mexico City trip had 9;
  contact sheets show them sideways because ffmpeg applied the bogus matrix). Grab stills with `-noautorotate` too.
- **A shot whose subject sits in the bottom 15 % of the frame fights the subtitle** (102 hook: the jaguar walked along
  the fence bottom). A zoom can't lift it (the crop clamps at the frame edge): pick the moment the subject is
  higher, or split the caption so its words land on the next shot.
- **Note captions over a shot where someone is audibly saying something else confuse viewers** (102: the docent's
  next sentence under an Amur-leopard number note): mute those shots (`audio: mute`) and let the music carry.

- **`tighten` replaces hand-made skips, and its spans can swallow a caption's first or last word** (111). Re-merge the manual spans, clamp auto spans to caption edges, and compute PiP times *after* tighten (111's `tighten_merge.py`; a generic `--keep-manual` is on the to-do list).
- **When you mute a talking shot, say why in its note** (109). Lines muted "for no reason" were real content.
- **Overpass on a 70 km metro box times out at `major` (down to tertiary)** (108). Fetch motorway–secondary for the whole box plus minor roads around the stops. **One-way tags on a drive-through safari road don't chain** (110), so route that leg in `walk` mode.

- **Overlays must never overlap (creator, ep 100 review: 「以后你也要着重关心，要把这种事情不要再发生」).** A title's sub-line ran into a two-line caption. Since 2026-10-08:
  - The renderer lifts every title block clear of any bottom caption shown while the title is up (`overlays.title_card(limit=…)`, `scripts/test_title_clear.py`).
  - `lint` warns when a top note overlaps the place tag, and when two captions share a slot at the same moment.
  - QA must still check every title, tag, note and card frame where text meets text.
- **A subject too small for B-roll: pre-cut a push-in and lay it as a full-frame pip (131).** The guide's "monkey-faced
  lion" relief never filled more than ~15 % of any frame, so swapping in another moment of the same clip as `broll`
  (which takes no zoom) still showed a tiny lion; both review seats flagged it. A 3-s crop (1.8×) slowed to 7.4 s with a
  slow `zoompan`, graded like the EDL, saved to `edit/outside/` and used as `pip` with `w: 1.0, border: 0,
  under_subs: true` put the face on screen under his line (cold open + the main telling).

- **His first raw-footage review of a batch cut (Guatemala, 2026-12-06): we cut too much, and the fixes were small.**
  - 「这段可以多留一点」 almost always pointed at the plain observations trimmed out of a clip he talks in (fruit stalls
    on the street, a second fast-food menu, eating the dish to the end). Keep a talking clip's simple observations; trim
    only retakes, fillers and dead air.
  - Practical information people give him on camera stays, e.g. how a pharmacist told him to take a pill. Don't cut it as
    "advice"; caption it as what was said.
  - When something can't be shown the way it is usually seen (a landmark under scaffolding), and he says 「没有拍到经典的场景」,
    lay a licensed photo of the classic view (Wikimedia CC, credit on screen and in the description) under that line for
    about 4 s.
  - Every episode ends with a next-episode teaser: one line plus 3–4 quick cuts from the next episode's own raw footage
    (~8 s, text baked into the clip). He welcomes fast cuts like this.
  - Captions: when he speaks to someone in passing (「你这个小朋友，你在卖东西」), drop the vocative 你; delete a restart
    (「mole酱做的 mole酱裹的」) from the audio too; out-of-focus seconds go.
  - Implausible ASR words that both models agree on (十字路 on a cobbled street, 香菇 for a green sauce) are still
    worth a line in HANDOFF with the likely alternative (石子路, 浆果): he corrected both, and a flagged guess saves him a note.

- **His first full-cut review of a batch episode (2026-12-06): four general rules.**
  - **Under AI narration, the clip's own sound goes.** Mute the clip (or fade it out) wherever a TTS line plays, unless
    what we say there matters; then don't put narration over it at all. Two voices or a voice over chatter reads as
    「非常 conflicting」. Check every `voiceover` window, not only the ones he points at.
  - **The first 3 s must be steady.** A handheld push-in (crop 1.8× + slow-mo) magnified the hand shake; he expects a
    viewer to tap 「不想看」 on a wobbly first frame. Use a smooth Ken Burns on a sharp still for a small subject, and
    open on a stable shot.
  - **No B-roll while he points at something** (「指着对面那扇门」): the cut-away hides what the words refer to. Keep the
    B-roll for a stretch where the picture is not the subject of the sentence, and keep it near the place it shows.
  - **Place labels are bilingual everywhere** (tags, airport names, route-map stops, title cards): Chinese plus the
    English or local name. A tag with only one language is incomplete.
    It cuts both ways: an English-only venue name needs its Chinese side too (「Raíces 餐厅」「Naomi's Caffe 咖啡馆」), and
    route-map stops/labels count as labels. Longer bilingual map labels can land on the route line: re-check the last frame.
  - Smaller: when he says a year vaguely (「16几几年」), caption what he said and put the sourced year in a note
    phrased plainly (「建于1694年」), not as a correction; when a guide/he lists colours or items, a small on-screen
    swatch panel that highlights each one as it is said lands well.

- **Wildlife episodes: the animal must be readable, or the shot goes (2026-12-30).** Treetop animals shot wide are green noise.
  - Where a guide has a spotting scope, use the phone-through-scope video. Show the round scope view on black for ~4 s, then cut to a
    full-width crop of the same clip.
  - When the guide explains a body part (head, tail) while the camera shows a far dot, lay that audio over scope footage of
    the same animal: write a wav on the scope clip's own timeline and set it as `audio_src`. Check that the words and the part match.
  - Crops need source pixels: a 1080×1920 clip survives a full-width crop, a 478×850 messenger copy does not (keep it as a pillarbox).
  - Look at the sheet, not the transcript: 28 s of "look, there" over leaves read fine as text and was dead on screen.
- **Narration never talks about the research (2026-12-30).** No "there is no agreed answer", "in the records we could find", "nobody can say".
  Tell what people say as what people say, put the sourced fact next to it, and word it so it claims no link ("another small plane also…").
  Gaps in the research go in the handoff.
- **A messenger-size portrait clip between full-frame shots needs the blurred fill, not black sides.** Black sides are for round
  scope footage, where the frame is already black.
- **Phone photos and videos earn their place.** Test each one: would the film be worse without it? Cut the rest. Portrait stills on
  blurred sides are the first to go; crop to full width when the subject fits.
- **Card shots (`card.image`) silently draw no `pip`, no `subs` and little sound**, so a tally card or a note attached to a
  still never shows. Bake the still's slow zoom to an mp4 and lay it as a full-frame `under_subs` pip over a live clip with natural sound.
- **Print a 1-s RMS table of every preview.** It found what frames can't: the hero animal scene 20 dB under the rest, digital
  silence under muted scope clips, and aircraft and boat engines louder than any voice.
- **Compare the picture and sound stream lengths of every preview (`ffprobe -show_entries stream=codec_type,duration`); more than
  0.1 s apart means drift.** On a 26-min cut 23 shots had an `out` past their clip's last frame: each segment came out a few frames
  short while its sound kept the full length, 5.7 s by the end. Two watch-throughs on frame sheets missed it, because sheets
  carry picture time only. `lint` now fails on such shots (`past_clip_end`); clamp `out` to the picture stream in the build script.
- **A running tally must not show its total** ("1/19" and 19 empty dots on the first card answered "how many will we meet?").
  Use `"hide_total": true` in the tally spec and reveal the number on the recap grid only.
- **An rms hole belongs to the shot at that time in the sound, not to the one you suspect.** Look the second up in the EDL first:
  a quiet spot blamed on a muted photo was the denoised tail of the shot before it.

## Audio & music

- YouTube Audio Library "no attribution required" tracks are the only claim-safe music. Record
  licenses in `edit/music/LICENSES.md`. **Fetch with ZERO download dialogs (verified 2026-09-28).**
  Never click Studio's Download button: it navigates to the file and Chrome (set to "ask where to
  save") pops a native Save dialog that nobody may be there to dismiss. Instead, in a NEW Studio
  Audio-library tab (claude-in-chrome `javascript_tool`):
  1. Hook `XMLHttpRequest.prototype.open/setRequestHeader/send` to capture the request whose URL
     contains `creator_music/get_tracks` (url, headers, JSON body, response), and add a safety net:
     `navigation.addEventListener('navigate', e => { if (/googlevideo/.test(e.destination.url)) e.preventDefault() })`.
  2. Click a row's **Play** button (preview only — can't download). The page sends get_tracks with
     `mask: {includeStreamingUrl: true}` (128 kbps preview — not what we want).
  3. Replay it with `fetch(url, {method:'POST', headers, credentials:'include', body: JSON.stringify({...body, trackIds:[<id>], mask:{includeDownloadUrl:true}})})`
     → `tracks[0].downloadAudioUrl` = itag 25, 320 kbps. Track ids: `ytmus-library-row` elements'
     `.audioTrack.trackId` (titles/moods/durations are there too); re-press Play if auth expires.
  4. Tool output redacts URL query strings, so make the page `fetch(downloadAudioUrl, {mode:'no-cors', headers:{Range:'bytes=0-1'}})`
     and read the full URL from `read_network_requests(urlPattern='videoplayback')` (the
     redirector.googlevideo.com one), then `curl -L -o <file>.mp3 "<url>"` → HTTP 200, full file.
  5. ffprobe (~320 kbps, right duration); add to `~/Movies/yt-music-library/INDEX.md`.
  (A background tab can't receive typed search text — pick tracks by reading row data, scrolling or
  filtering via the page's own controls with JS.)
- **Since 2026-10-20 the creator allows automatic downloads for studio.youtube.com in Chrome**, so Studio's own
  **Download** button saves straight to `~/Downloads/<Title> - <Artist>.mp3` (320 kbps, no dialog). Use that instead of the
  get_tracks replay above, which a permission check now refuses (signed-URL capture). Search one title at a time in
  the library's filter box, hover the row, and click Download. The full catalogue is larger than the paged list: a title
  search finds tracks back to 2016. If downloads stop again, ask the creator; don't work around it (ep 116).
- **Shared music library:** every track you fetch also goes to `~/Movies/yt-music-library/`
  (outside the repo — audio isn't ours to redistribute) with a row in its `INDEX.md` (title, artist,
  license, mood, used-in episodes). Check the library first; reuse is fine across episodes that
  aren't back to back, and it keeps working when no browser is available.
- Music by section, crossfaded; duck under speech (subtitle intervals). Start around
  `music_volume` 0.33 / `music_duck` 0.06; montage-only stretches can feel too quiet, but the
  creator found 0.42 too loud overall.
- Don't let a track restart from the top at a section boundary unless intended (reviewer caught one).
- Final loudness −14 LUFS integrated, true peak ≤ −1.5 dBTP. Since 2026-10-01 the renderer guarantees this by measuring the encoded AAC and correcting in a loop. Read the numbers from `render_status.json` → `audio`; there's no need to re-measure (see "Audio pipeline 2026-10-01" below).
- **Check every Audio Library track for vocals before placing it** (whisper-cli on the track; the
  library's "mood" tags don't say). Ep 85's "When It Ends" (Cosplay) is a breakup song sung end to end
  and "Sky Is The Limit" (Anno Domini Beats) starts singing at ~27.7 s — QA caught lyrics over the
  finale. Instrumental-only under narration and note captions, or stop the section before the vocals.
  Full-library audit 2026-10-08 (whisper turbo, no VAD, whole track): clear sung vocals in Ancient History
  (Bosley), Magnolia Town (Patrick Jordan-Patrikios), Our Last Night (Televisions), Sky Is The Limit. It
  MISSED When It Ends (known sung), so a "clean" result is a lower bound: still listen or run Demucs
  vocals + whisper on any track you place under speech.
- **Demucs vocal-stem loudness over time is the reliable vocal check; whisper is not (ep 116).** Whole-track whisper
  looped fake lyrics on two instrumentals (A Stroll Alone, Moonlight Magic; both stems −68/−69 LUFS = clean), and whisper+VAD
  on the stem printed nothing for Among The Stars, whose vocal stem sits at −11 LUFS all the way through (vocal chops) →
  rejected. Read the stem's short-term loudness every 4 s: a clean track stays below about −60, and anything above about
  −35 is a voice or a lead the creator may hear as one. Short events (Defying Gravity 37–42 s, F16 0–8 s and 64–76 s) are
  fine as long as the `in` keeps the used range off them.
- **Never rewrite a shell script in place while it runs** (`cat > x.sh`): bash reads scripts lazily, so running copies execute garbage (2026-10-09: rewriting `render_lock.sh` killed 113's queued assemble step). Write a new file and `mv` it over (new inode).
- **Copyright sweep method (101–112, 2026-10-09):** scan each audible shot's OWN source audio over its kept
  ranges (not the preview mix — the licensed bed trips every music detector). Demucs two-stems → whisper
  large-v3 on the vocal stem behind a silero VAD gate (ungated whisper invents lyrics on silence) + a tonal
  check on the no-vocals stem calibrated on known car-stereo/PA clips. Found recorded music in 9 of 12
  episodes (taxi/car radio, shop, restaurant, bar, entrance speakers) that earlier passes missed → gated
  stems via `audio_src` or mute; residual music −49…−72 dBFS. A choir under speech can't be stemmed: mute or ask.
- **GoPro clips end with the camera's stop-button click**; in a quiet mix (or after a `gain_db` lift)
  it lands 10–20 dB above its surroundings. Trim out-points ~0.1–0.3 s before the clip end.
- **Synthetic sfx transients beat the limiter:** a white-noise shutter click at gain 0.6 pushed true
  peak to −0.1 dBTP; 0.3 was still audible and measured −1.9. Re-measure true peak after adding sfx.
- **Loud engine/wind noise (boats, cars): let music cover it.** Silent travel shots on a boat →
  `audio: mute` (or ambient) and let the music carry; talking shots → denoise/high-pass the voice
  and keep music a bit higher than usual under it.
- **A track can appear twice in `music` with different `in`s since e897dab (2026-09-28).** Before that, the second use silently replayed the first entry's `in`/`gain` (ep 96 QA: Cafecito at 110 s replayed its 20 s passage). EDLs of 86, 88, 89 and 91–95 reuse tracks, so their next render sounds different from what their QA heard. Also keep the two uses' passages apart: a section plays `in` → `in` + its length + 5 s, so the next use's `in` should start after that (ep 96's second Cafecito overlapped the first by 8 s).
- **Crossfades are equal-power over a 2.5 s window before the start shot (fixed 682f6ae, 2026-09-28).** Before the fix, both songs played at full level for up to 5 s (ep 96 QA). A section's track time at its start shot is unchanged.
- **Some Audio Library tracks open near-silent for ~20 s** (ep 97: Rolling Hills sits ~−30 LUFS until 20 s), so a payoff section sounded empty. Measure the first 30 s of every track and set `in` past a quiet intro.
- **Level fixes can push true peak over −1.5 dBTP** (ep 97: +4 dB on quiet shots moved the loudnorm gain and the opening music peaked at −1.3). Re-measure after any gain change; `"gain": -1.5` on the offending music entry fixed it. *(Since 2026-10-01 the master loop lowers its ceiling by itself. Boosted shots also get a peak guard.)*
- **Two ASR passes of the same model can disagree on short exclamations** (ep 97: 好嘞 vs 好累 between Qwen runs). Prefer the reading two different models share; for one-word interjections, drop them rather than guess.
- **Qwen "oh oh" is NOT a reliable vocal detector for music.** It outputs "oh oh" on most instrumentals (even a waltz) and missed real chants. Listen to suspicious tracks, or ask for a listen at review.
- The agent's shell is zsh: `for s in "A 1" "B 2"; do set -- $s` doesn't word-split — wrap such
  loops in `bash -c '…'` or use arrays.

- This ffmpeg has no drawtext/subtitles: all text is Pillow PNG overlays. Lay text out from the
  font's real ink box (`textbbox`) — heavy CJK faces overflow their nominal size (title/subtitle
  overlapped once).
- Bump `overlays.VERSION` whenever overlay looks change, or cached PNGs/segments silently persist.
- Per-frame zoom: ffmpeg `crop` evaluates `iw/ih` once — compute the offset from the same per-frame
  zoom expression (the push-in drifted to the top-left before this fix).
- Threads writing the same status file need a lock.
- **Per-frame audio expressions need sample-count timestamps** (`asetpts=N/SR/TB`): after `amix`
  of looped inputs, PTS can jump and the music-duck `volume` expression randomly evaluated to 0 —
  whole stretches of dead air that changed run to run. Always measure per-second loudness of the
  preview (no second below ~−35 dBFS) before handing it over.
- Music entries accept `in` (skip a quiet intro) and `gain` (dB); tracks are auto-matched to −14 LUFS.
- Shots accept `gain_db` (−24..+12) to lift a quiet/distant speaker (a guide ~6 LU under the creator
  needed +8 dB on ep 85) before the final loudnorm.
- **Music timing math:** a section's track fades in 2.5 s BEFORE its start shot, so the track time at
  the start shot = `in` + 2.5 s. Needed for beat-synced cuts; also compute where vocals would land.
- Final master: 4K HEVC Main10 ~100 Mb/s `.mov`, graded in 10-bit, at `02 - Export/<folder name>.mov`.
- *(Superseded 2026-10-01 by 60 ms equal-power crossfades with source handles. The 12 ms out/in fades left a 24 ms dropout at every cut; they are now only a fallback where neither side has a handle.)* **Every shot's audio gets 12 ms edge fades** (renderer default since ep 86): a hard cut on wind noise clicked
  (~2000-unit sample step) even with no stop-button click nearby. Cache key bumped with it.
- **Title-card sub-lines need an outline** on bright rock/sand (ep 86 QA: unreadable at 1:00) — done in `overlays.title_card`.
- **A quiet guide / relayed explanation sinks under the mix:** measure the voice stem per shot and lift with `gain_db`
  (ep 86: guide Q&A +10 dB, the Alien Throne talk +4, the Chaco line +5) — check this in round 1, not round 2.
- **`tighten` rewrites every talking shot's `skip` list** (it drops hand-made skips): keep manual skips in a small merge script and run it after tighten (ep 90's `edit/scripts/merge_manual_skips.py`).
- *(Superseded 2026-10-01: the linear master loop lands at −14.0 ±0.2.)* **Why previews land at −14.9/−15.0 LUFS, not −14 (measured ep 90):** the pre-loudnorm mix is ~−18 LUFS with true peaks ~−2.5 dBTP; raising it 4 dB would break the −1.5 dBTP ceiling, so single-pass dynamic loudnorm stops ~0.9 LU short. The post-limiter is NOT the cause (same −14.9 without it), and a pre-limiter only gained 0.1–0.2 LU. Within ±1 LU; fixing it properly needs speech-peak compression before loudnorm.
- **Reviewers must not write QA remarks into shot `note`s** (ep 90 round 2 appended "| QA2: …" to card titles) — changelogs go in the report / HANDOFF.
- **GoPro clips start with ~40–66 ms of digital silence** (ep 87 QA heard gaps at 1:44/1:48 in the music-free
  section): a shot with audio should never start at `in: 0.0` — use ≥ 0.1. Measured on the cached segment WAVs
  (`/tmp/yt-editor/<project>/seg_*/sNNN_*.wav`); afftdn was NOT the cause (tested on a tone + a real clip).

- **Reusing a short track within one episode needs the arithmetic, not a guess (ep 100):** list every section's span and each reuse's `in`; the second use must start after the first use's `in` + span + 5 s AND end before the track does (or it loops back into audio already heard). With 12 sections and 7 fetched tracks three reuses failed both tests; fetching two more tracks was cheaper than fiddling `in`s.

- **A 2:17 track under a 3:27 section loops back to its start** (102 round 1: a 2-s near-silent hole at the loop
  point, caught by the per-second loudness scan). Check every section's span against the track length (+ `in` +
  2.5 s lead) before the first render.

### Audio pipeline 2026-10-01 (research R1, R2, R3, R11-lite; measured on 100 / 102 / 104)
- **The "two-pass linear" loudnorm never ran linear.** ffmpeg only goes linear when the measured TP fits, and on
  our mixes (peak-to-loudness ratio 15–20 dB) it never did. Every master was really an AGC.
  102 and 104 ended at −1.2 / −1.4 dBTP. The new master: linear gain → 4×-oversampled limiter
  (ceiling −2.5 dBFS) → AAC → decode and measure → correct the ceiling or gain (≤ 4 tries).
  Results: 100 −14.2 LUFS / −2.1 dBTP, 102 −14.0 / −1.9, 104 −14.0 / −2.1.
- **ffmpeg's native `aac` overshoots badly on limited music.** On 102 it went +1.7 to +4.4 dB over the ceiling,
  and lowering the ceiling made it *worse*. AudioToolbox `aac_at` stays within about +0.4 dB and is sample-aligned.
  The renderer uses `aac_at` when it's available. If you ever see TP chaos, check the encoder first.
- **The linear master keeps the edit's own balance, and that cuts both ways.** LRA rose (102: 8.7 → 12.6) because the AGC
  no longer lifts quiet passages. 102's quietest captioned lines (a distant guide) are about 3 LU quieter than under the old AGC.
  Level uneven speech per shot with `gain_db` (R4 below). Don't count on the master to do it.
- **TTS:** the edge-tts output keeps a peak-to-loudness ratio of about 19 dB. The VO chain (high-pass, EQ, de-ess,
  4:1 compressor, limiter) brings it to about 11. The level is the **median caption loudness** of the
  episode's on-camera speech (+0.5 LU). The power mean is dominated by loud lines: after the master limiter
  it left narration 2.5–5.7 LU above the median line. The old fixed `+4.5 dB` made 102's lines the loudest voice
  in the video (+4.4 LU over the median line). They are now −0.1. Re-transcribed: identical to before.
- **Cuts:** the dialogue track is overlap-added with 60 ms equal-power crossfades using 30 ms of real source sound past
  each edit point. In 100, digital silence at 59 of 65 cuts with sound on both sides went to 0. In 104, < −60 dBFS
  dips at skip joins went from 18 to 2. The remaining dips match the same statistic 0.15 s away from any cut.
- **Peak guard (R3)** has an adaptive ceiling (shot loudness + 12 dB), not a fixed −9 dBFS. Boosted shots range from −41
  LUFS (102) to −14 LUFS (95 s063), and one fixed ceiling is wrong for one end or the other.
- Video and audio segments have separate caches. An audio change re-renders only PCM: about 30 s for a 12-minute episode.
- **Lint now warns** about narration over 4 字/s or < 0.3 s after a cut, 60 s of talk with no ≥ 4 s break, and > 3 sfx per minute.
  On 95–104: 100 has a 163 s talk run (3:54–6:37), 95 one of 127 s, and 102's Cat Haven line runs 5.0 字/s.

- **R4 dialogue levelling (render time, not in the EDL):** each voice shot's caption-window speech is measured after
  denoise + manual `gain_db`. Shots more than 3 LU from the speech-time-weighted median move to the band edge
  (−6…+8 dB). Captions under narration are skipped. On 102 it took the linear master's LRA from 12.6 to 8.4,
  and the quietest 10% of lines from −23.5 to −20.5 (original AGC'd preview: −20.7). **A ±2 LU band flattened 100 to
  LRA 6.0**, which is too flat for a vlog. The band is ±3 (100: 8.4 → 7.0).
- **The linear master changes the music/speech balance on talk-quiet episodes.** On 102, music-only stretches went from +1.7
  to about +3 LU above the median spoken line, because the old AGC used to pull montages down. Levelling doesn't fix that;
  R6 (music level relative to speech) would. Until then, lower `music_volume` if the montage music feels loud.

### Audio follow-ups (research 2026-10-01, not done yet, in priority order)
1. *(R4 dialogue levelling: done at render time, see below.)*
2. **R5 duck shape.** Today's duck ramps are symmetric, linear in amplitude, 0.5 s. Replace them with dB-domain ramps that
   reach the duck 0.1 s before the first word (0.25 s attack), hold 0.4 s, and release over 1.1 s. In gaps < 3 s, rise only
   halfway. Render the envelope as audio and `amultiply`, which also removes the per-frame-expression bug class.
3. **R6 adaptive duck depth + music level.** Put the music about 15 LU under each speech window's own loudness (clamped to
   8–22 dB), and keep `music_duck` as a floor. Do it together with R5. Also tie the un-ducked `music_volume` to the
   episode's median speech level: the linear master left 102's music-only stretches about 3 LU over its median line.
4. **R7 music endings + R10a no raw loop.** Back-time the last track (`"end": "natural"`) so it ends on its own final hit.
   Stop fading 5 s from mid-song, and button sections on a bar line. Extend a short track with a bar-aligned internal edit,
   never `-stream_loop`.
5. **R8 beat grid.** Write `edit/music/.analysis/<file>.json` (librosa, or the `exp/beats.py` fallback). Snap a section's
   `in` so a downbeat lands on its start shot when confidence is ≥ 0.5.
6. **R9 montage cuts on beats.** Proposals, or `--apply`, for ±0.25 s out-point moves on speechless shots inside music
   sections. Report the "% of montage cuts on beat" in QA. Do it after R8.
7. **R10b/c silence as a tool.** Lint ≥ 1 music-free stretch of ≥ 4 s per 3–4 min. Music stops (not ducks) for
   reveals, and doesn't come back under a punchline.
8. **R11 full: J/L-cuts.** Add `audio_lead` / `audio_tail` per shot. The handle and overlap-add machinery exists now, so only
   the per-shot handle length and a lint against speech in the handle are missing.
9. **R12 ambience beds + nat pops.** One continuous location bed under a montage, J-cut 0.5–1.5 s ahead.
10. **R13 SFX:** add `align: peak`, `level_lu`, `duck_music`. Lint: the same file > 2× per episode, an sfx over speech,
    a whoosh on a static cut.
11. **R14 remaining VO lints:** audio longer than its window − 0.5 s, narration over on-camera speech, < 1.5 s between lines.
12. **R15 PCM audio in the final `.mov`.** Verify with one private YouTube upload first.

- **Find wind by the low-band share, then `"denoise": "wind"` (124 C11, 2026-11-10).** In the Demucs sweep, measure each
  audible shot's energy below 150 Hz against 150–4000 Hz. Street shots sat at 11–29 %; the Bund rail (0146) at 50–80 %,
  and its line 「在讲解应该怎么拍」 was only 1.7 dB over the bed. Shot `"denoise": "wind"` cut the low band by 10–11 dB,
  and whisper still heard every word. The same key now works on `make_short.py` segments (and `audio_from`), so a Short
  cut from that shot sounds like the film (`scripts/test_short_denoise.py`).
- **A Short's CTA needs ~3 s of picture after the last line.** When the open loop stops on a line near the end of its
  clip, `make_short` refuses to build. Append 2.5–3.5 s of muted B-roll that gives nothing away, e.g. the boat on the
  river after the photographers, or the opening shot's continuation, which also makes the Short loop.

- **Spectral flatness of the Demucs instrumental stem flags shop/restaurant music without listening (131).** Per clip,
  the median flatness of the no-vocals stem: crowd, fountain, sizzling and street sat at 0.2–0.55; the soup house,
  airport curb and a shrine sat at 0.07–0.14 (tonal = music or hum). Combined with level (≥ −32 dBFS indoors) it picked
  the four clips to play from their voice stem (`audio_src`). One Demucs pass over 65 clips + 6 candidate tracks
  (32 min of audio) took ~8.5 min under load.
- **ElevenLabs from Python: send a User-Agent.** `urllib` with no UA got HTTP 403 from the API; the same call with
  `User-Agent: curl/8.0` and `output_format=mp3_44100_128` worked (192 kbps may need a higher plan). Mr. Chen
  (eleven_v4) speaks Chinese at ~5.0 字/s, faster than Yunxi −5 % (~4.7): budget windows at 5 字/s + 0.5 s.

## Review surfaces (pages)

- Plain Chinese, no jargon; default view shows only what's needed (keep / trim / subtitle text);
  everything else under "更多设置".
- Must feel like YouTube: controls overlay on hover, `current / total` time, space/K/arrow/F keys that
  also work in fullscreen (capture-phase key handler so native controls don't double-toggle).
  Browsers "click" a focused button on Space **keyup**: stop buttons taking focus on mousedown and
  swallow Space keyup too — otherwise Space after clicking fullscreen exits fullscreen.
  With a native `<video controls>`, KEEP its fullscreen button (the creator dislikes it removed);
  on `fullscreenchange` blur the focused element so Space reaches the page, and when the key
  target IS the <video>, let the browser handle Space.
- Click on the picture = play/pause with a big centered ▶ while paused (YouTube feel); exclude the
  native control bar (bottom ~20% / 44 px). Browser automation's clicks/keys often don't reach a
  background Chrome window — verify page logic with dispatched events and ask the creator to try.
- **Never overwrite the file a page is playing.** Each preview render is also hardlinked to
  `edit/previews/preview-<time>.mp4`; the page plays a version, polls for a newer one, swaps
  quietly (keeping position) when paused, and only offers a "新预览已生成" button while playing.
  Release the old <video> (`removeAttribute('src'); load()`) before swapping or the new one stalls.
  Automation tabs are often `visibilityState: hidden`: Chrome defers media loading and drops
  synthetic input there — don't mistake that for a page bug.
- The shot list follows playback (sticky player, active card scrolled into view, pause-follow on
  manual scroll). End the list with a visible "已经到最后一段了" marker, not blank space.
- The "unsaved" flag must compare content, not fire on any input event.
- Every page gets a designed favicon and a descriptive, live tab title.

## Packaging & publishing

- YouTube thumbnails: 16:9, 1280×720+, 50 MB on desktop/API (2 MB only on the mobile app).
  Bilibili covers: 16:10 (≥1146×717), ≤5 MB — export both (`thumbnail_generator/export.py`).
- Thumbnail frames: check eyes/mouth rules on full-res frames; dark snorkel masks hide eyes.
- Keep title claims literally true (the stingrays were at Salt Pond Bay, not Trunk Bay — don't put
  them side by side in a title).
- Never print cookie/token contents to output (redirect verbose CLI logs to a file, grep results).
- **edge-tts dies with `WSServerHandshakeError: 403` when Microsoft rotates the Sec-MS-GEC client
  version** (2026-10-14/15: 102 and 103 Shorts shipped with `"cta": {"voice": false}` because of it,
  silently dropping the spoken CTA). Fix: `./venv/bin/pip install -U edge-tts` (7.2.8 → 7.3.1 fixed it),
  then delete the stale `edit/tts/short_cta_*.part.mp3`. Don't work around it by turning the voice off.
- **Shorts covers (ep 104):** vertical 1080×1920 from a retouched 4K frame, 2-line heavy title + small
  grey pill, centred in the 4:5 safe area; the art director rejected a frame whose title covered the
  walker/tunnel exit, and asked to zoom 14 % from the top to drop a car dashboard. Script:
  104's `edit/scripts/make_short_covers.py`.
- **Title vs A/B thumbnail (ep 104):** if a Studio thumbnail challenger carries a claim (「比大峡谷还深」),
  keep that claim out of the title, or one A/B arm says it twice; the 3-seat debate caught it.

- **Two-part episodes (a festival night + a store visit, 127):** the cover agent found that one cover can't carry both
  halves (a diagonal split failed the art director), and at 168 px the festival/night covers won the blind read. Lead
  the packaging with the stronger *state* (festival, night) and name the second half in the title's second clause. A
  title that leads with the half that starts at 3:22 is a promise the first minutes don't keep.
- **A Short's open loop needs a payoff the long video SHOWS (126).** 「大屏格子里全是真人」 was proposed, but the reveal is its own
  payoff and the long video only *tells* (a note) that the screen opens, so the 「what's behind it?」 hook would be fake. The
  fridge-magnet wall worked instead: stop on 「我应该就买一个杭州」, the long video shows what he bought (99元) and ends on the
  magnets, and it echoes the main cover. `make_short.py` needs ~2.9 s after the last spoken line for the CTA: plan a quiet
  tail shot (the clip's own end may be too close; the build tells you how much is missing).

- **B站 16:10 covers: re-crop from the source, don't blur-pad (131 art director).** `export_for_platforms`' default
  pad mode adds blurred bands that read as a frame; build the 16:10 version from the same source frame with a taller
  window and re-place the text. Also keep the title stroke thin (~4–5 % of the font size): 7.5 % read as a sticker.

- **Disk: drop the render caches as soon as the final is checked, not after the upload (creator, 2026-12-07).** On
  12/06 two `/tmp/yt-editor/<project>/seg_3840` caches (~30 GB each) left the disk at 3–6 GB and killed 133's final
  render. `render --final` now deletes that episode's `seg_3840` / `seg_1920` itself once the master's length matches the
  plan (`--keep-cache` keeps them for a re-render); a later `--preview` drops a `seg_3840` older than the master.
  `scripts/render_lock.sh` waits (re-checks every minute, logs why) until 60 GB are free for a `--final`, 20 GB for any
  other render; `scripts/status.py` shows 磁盘可用 on its first line, red under 40 GB.

## Sources behind the retention rules (research 2026-09-28)

YouTube Help — audience retention / intro metric: https://support.google.com/youtube/answer/9314415 ·
chapters: https://support.google.com/youtube/answer/9884579 · end screens:
https://support.google.com/youtube/answer/6388789 · related-video/Shorts guide:
https://blog.youtube/creator-and-artist-stories/youtube-related-videos-traffic-guide/ · retention
benchmarks: https://humbleandbrag.com/blog/youtube-audience-retention-benchmarks · audio quality vs
credibility: https://dornsife.usc.edu/news/stories/norbert-schwarz-research-links-sound-quality-belief/ ·
Bilibili practice (secondary): https://www.huasheng.ai/insights/bilibili-video-best-practices/ ·
storytelling: https://1of10.com/blog/storytelling-techniques-top-youtubers-use-to-keep-viewers-hooked/
Travel-vlog-specific data is scarce; treat numbers as targets, and learn from the channel's own
analytics (retention graphs) once available.

## Explainer / workflow videos (ep 113, 2026-10-08/09)

A narrated explainer is a different job from a travel cut. What made 113 work, and what the creator corrected:
- **Plan → script → critics → revise before any asset.** Two independent critics on the script (viewer/language + facts/privacy) caught a late hook, ~60 s of repetition, undefined terms and a wrong visual before anything was rendered. Then two brevity editors per revision; keep the creator's own wording and metaphors (像魔术师一样, 磨合) — editors may shorten, never paraphrase his quotes.
- **Structure he asked for: overview first, then each step, then the tools.** Show the whole workflow as one diagram, walk one real video through the steps, and only then introduce the pages as tools serving those steps (not as standalone segments).
- **Claim → show the real clip.** Whenever the narration says the agent did something (researched X, added Y), cut to that exact moment of the finished video, labelled 「成片里」. Viewers who never saw the trip are lost otherwise.
- **Every rule gets one real example** (a real caption merge, real ASR background lines, a real date that was removed, a real push-in clip). "画面上不写日期" alone is too vague.
- **His framing, not ours:** the agent has *memory* worked out in conversation (skills + LESSONS + memory), not "rules it follows"; no episode numbers anywhere (he doesn't number videos publicly — scrub "98 - " from page titles on the fly); don't explain Claude Code / agents; call unpublished examples 「接下来几个视频里的」; no time figures he didn't state ("好几个小时", not "1–2 小时").
- **Screen recordings without touching his desktop:** headless Chrome against a sandbox copy of an episode (raw clips symlinked read-only, edit files copied), time-dilated ×14 (page clock, timers, media playbackRate and CSS animations all slowed; screenshots stamped with page time) → smooth 30 fps at 3840×2160. Chat demos post real (name-free) notes and real reply excerpts into the sandbox chat; simulate render progress by routing `/api/render*`. Type with `insert_text` and re-focus the textbox each keystroke (stretched timers steal focus). Blur anything private in footage **at the source** (replace the sandbox symlink with a blurred copy that keeps the source metadata, and blur the same shots in the sandbox preview) before recording: per-frame blurring of the page recordings missed frames, and the same sign showed up in two more clips (a second bus, the edge of another shot), so scan every clip the pages can show.
- **Web pages for the video:** GitHub/blog pages captured logged-out; blur the author's full name and any prices; hide third-party images; for a long README take one full-page screenshot and pan over it in the stage instead of recording a scroll (headless scroll captures came out blank). Inject the blur before first paint (or start the shot after it lands): a blur applied 1 s into the capture leaked the name for 0.7 s. Show web pages at their natural width, whole, like a browser — never cropped by a zoom (creator note).
- **Burned narration captions must fit one line;** split long sentences at the clause comma nearest the middle (recursive), keep page recordings above the caption band (window bottom ≤ ~78 % of the frame).
- **Never overwrite the preview the creator is watching** — write new versions to `edit/previews/`.
- **Bilingual:** an English narration track (edge-tts en-US-AndrewMultilingualNeural, one line per Chinese line, rate raised up to +25 % to fit the slot) mixed with the same music/sfx, plus captions_en.srt aligned to it; YouTube's API can't add audio tracks (Studio → Languages).
- **Voice choice (113, 2026-10-09):** audition by ear, 3 identical lines per candidate, in one folder he can open. His own ElevenLabs instant clones sounded "too northern" for a Shanghai speaker and were dropped; he picked the shared-library Mandarin voice **Lin** (eleven_multilingual_v2, stability 0.6, similarity 0.8, style 0, speed 1.2 — the API max) and then wanted it faster still: post `silenceremove` (pauses ≤ 0.25 s) + `atempo=1.1`. English track: a young American voice (**Liam**). Keep the API key in `.env` (gitignored); a key without `voices_read`/`user_read` can still synthesize but can't list voices or show quota.
- **Generate ElevenLabs per paragraph, then cut** (creator): per-line calls lose sentence-to-sentence prosody. Generate each section (≥ ~250 chars, `previous_text`/`next_text`, full-width punctuation, short sentences) with the with-timestamps endpoint and split into lines from the character alignment.
- **TTS-only text fixes:** polyphones (重复 → chóng) and run-on place names (「在纽约州，漂了一整天」) are fixed in the TTS field, not the caption; never read URLs aloud (ASR captions turn them into nonsense) — show them on screen.
- **Offer two voice versions when the voice is uncertain:** render identical picture with ElevenLabs and edge-tts and upload both unlisted so he picks by ear.

## Experiments (one or more new techniques per video — keep what works)

| Video | Technique | Result | Default from now on? |
|---|---|---|---|
| 81 | Original sunburst time cards + cartoon sfx | Liked on a light beach/food episode | Only for playful content |
| 82 | Same cards on a nature episode | "太幼稚" — replaced by overlay chapter titles | No → overlay titles default |
| 82 | Labelled arrows on tiny animals (orcas, bear, eagle) | Clear; must be located on 4K frames first | Yes, with Ken Burns |
| 82 | 4× timelapse of a long process (filleting) + note caption | Turned a dull 90 s into ~12 s | Yes for long processes |
| 84 | Animated route map card (`card.image` = Pillow-drawn 4K frames → mp4: dashed line drawing ABQ → Santa Fe → Bandelier → Ojo Caliente, inset of the whole state) after the opening title + a still recap with a "下一集" teaser as the end card | Reads in ~4 s, gives the day a shape and a calm end-screen background; reviewer-scored windows around it 8–9/10 | Yes for multi-stop days (script: 84's `edit/scripts/make_route_map.py`) |
| 84 | Limiter after loudnorm (true peak −1.2 → −1.9 dBTP) | Meets the −1.5 dBTP spec with no audible change | Yes (renderer default now) |
| 83 | Slow-motion reveal (`speed: 0.5`) on the bear's closest pass | Steppy: 30 fps source at 0.5× = 15 fps, fast pan, fence mesh strobed; reviewer 0/2 for looks | No — slow-mo without frame interpolation only on near-static shots (frame-to-frame change < ~5) |
| 85 | Freeze-frame + label cards: the shot's last frame (same grade) as `card.image` with Pillow-drawn name boxes + leader lines to the subject and a soft shutter click (`sfx`, gain 0.3); used 3×: "who are these statues" (Oppenheimer / Groves), "whose Nobel medal" (Reines 1995, read off the plaque), and the answer to the hook question on a bridge that's only in frame for 1 s (script: 85's `edit/scripts/make_freeze_frames.py`) | Reads instantly, labels land on the right subject when located on 4K frames; reviewers found no issues in 3 rounds; windows with a freeze scored 9–10/10 | Yes, for "who/what is that" beats and hook answers; ≤ 1 per ~45 s, keep the click quiet |
| 85 | J-cut into a new place with existing features: the arriving shot starts with 1.3 s of `broll` from the drive, so its first line ("我们先来到这里") is heard over the road | Smooth, no reviewer complaints; the chapter title appears over the B-roll (acceptable) | Yes at place changes that open on speech |
| 85 | Beat-synced drive montage: tempo from onset-envelope autocorrelation (numpy in asrvenv; 105 BPM), each shot 4 beats long, frame-rounded so cuts land within ±13 ms (round 2 fixed a +53 ms drift from 69- vs 68-frame shots) | Tighter, livelier 9 s drive; 1:00 window 10/10 | Yes for montages ≥ 3 shots; compute track time with the 2.5 s crossfade lead |
| 83 | Real-time punch-in "answer" beat: hard cut from the wide shot to a 1.25× static zoom on the same action, with the note answering the cold-open question ("这只黑熊，最后离我们有多近？" → "答案：隔着一道围栏，就在眼前") | Smooth and emphatic; reviewer 2/2; finale window 10/10 | Yes as the payoff beat for a hook question (the question must be one the footage can verify) |
| 86 | Ambient-only "breathing room": a music entry with `"file": null` (new renderer feature) drops the music for ~10 s at the widest stone-forest vista (3 silent shots, natural wind lifted +6 dB, one note "这里安静得，只剩下风声"), right after ~45 s of the guide talking; the next track fades back in on the next reveal | Reviewer r1: "resets the ear"; window scored 9/10; needs the stop-button clicks trimmed (a +6 dB lift exposed one) and ≥ 6 s length for the 2.5 s crossfades | Yes, once per video at the most striking silent vista, ≤ 12 s |
| 86 | Speed ramp on the drive in: same clip split into 1× (a "哇塞") → 6× (20 s of dirt two-track, note caption) → 1× (the guide's car ahead) | Reads as one continuous drive, 3 s instead of 23 s; no reviewer complaints | Yes for long approaches (driving/walking) with a real start and end beat |
| 87 | Animated then/now reconstruction card (`card.image` = mp4 built with ffmpeg alpha fades from Pillow layers, no renderer change): Pueblo Bonito's back wall today → translucent dashed "ghost" tiers build up floor by floor to the 4–5 stories the park panel states, labelled 现在 / 一千年前（示意）, then a picture-in-picture of the park panel's own reconstruction painting (perspective-corrected with `Image.QUAD`) as the source; placed right after the creator says "最高可能有四五层" (script: 87's `edit/scripts/make_freeze_frames.py`) | Round-1 reviewer: honest (示意 + source shown), PiP legible; window 2:30 scored 10/10; idea: J-cut it under the spoken line | Yes for ruins/rebuilt things with a verifiable original size; always label 示意 and show the source |
| 88 | Scale-comparison card (`card.image` mp4, no renderer change): the 30-ft "World's Largest Pistachio" frame gets a 0–30 ft ruler ("30 英尺 ≈ 9 米"), then five 1.75 m person silhouettes stack up beside it one by one, drawn to the statue's own pixel height, labelled 示意 + the sourced build year (script: 88's `edit/scripts/make_cards.py`) | Reads in ~2 s, turns a dull roadside statue into a "哦!" beat; round-1 reviewer: facts backed by research, only fix was a card zoom cropping the text (keep card zoom ≤ 1.04 when text sits near an edge) | Yes for big/tall things with a sourced size; the silhouettes must be scaled on the object's ground line in a located 4K frame |
| 88 | Local-time clock tags (`tag: "下午 4:38"` from camera clock − 2 h) on each golden-hour/sunset shot, instead of a timelapse | Gives the "last hour before sunset" a visible countdown with zero renderer work; reviewer verified the times | Yes for sunset/golden-hour runs |
| 89 | Animated depth gauge (new renderer feature `gauge`: a right-edge meter panel whose value eases from→to across a shot, PNG sequence at 10 fps; chained over the Natural Entrance descent 0 → −20 → −70 → −150 → −200 → −230 m, landing on −230 as the Big Room title appears, held in the elevator) | Turned ~15 s of dark, shaky descent into a countdown with a destination; round-1 reviewer "clear and believable"; windows around it 10 and 8/10. Only endpoints are facts (NPS 229–230 m) — the in-between values are interpolated | Yes for descents/ascents (caves, mines, towers, dives, elevators, altitude drives) |
| 90 | Series-finale recap montage (`card.image` mp4, no renderer change): one 3-beat shot per episode 84→90 from the other projects' raw clips (their grades), labelled with the episode number, place and date, cut on Purple Desire's beat (136 BPM, frame-rounded; music `in` chosen so the card starts on a beat), last shot holds 6 beats with "8 天 · 7 集 · 完" + the 三连 line; followed by an animated whole-series route map (legs drawn episode by episode, list of 84–90) and the end card | Reads as a proper finale; round-2 window 3:30 scored 10/10; reviewers found no issues with it. Cost: ~2 min to render, no new code | Yes for every series finale (script: 90's `edit/scripts/make_cards.py` `recap()` + `maps()`) |
| 90 | Periodic-table chapter card "[Al 13] buquerque" (original design, Pillow + alpha-fade layers) and a green sci-fi "1947 档案解密" HUD card (scan lines, corner brackets, a sliding scan bar via ffmpeg overlay `y=mod(t*H/2,H)`, three dated facts fading in) | Both read instantly; windows around them 9–10/10; the HUD turned a spoken "据说有外星人" into three sourced facts | Yes as themed cards when the place has a strong pop-culture identity; keep facts from research.md only |
| 92 | Natural-sound-first cold open (no renderer change): the first music entry is `"file": null`, the first track starts on shot 3 at 5.3 s, so its 2.5 s fade-in leaves ~2.8 s of pure waves + sea lions before the music swells in under the question line | Both reviewers: natural sound clearly audible (RMS −36…−10 dB), smooth swell, no clicks; 0:00 window 9/10 | Yes for animal/nature openings with strong ambient sound; keep the silent-music stretch ≤ 3 s and lift the ambience (`gain_db` +8) |
| 92 | "Spot the difference" species card (`card.image` mp4 built with Pillow, no renderer change): real 4K crops from the same day (sea lion at La Jolla Cove vs harbor seals at Children's Pool) fade in side by side, then 3 sourced difference rows (耳朵/上岸/声音) pop in with a small overshoot, 1.3 s apart; set up by the creator's own confusion ("这也是海狮，不是海豹") and followed by the comment question | Reviewers: facts match research, readable, no overlap; 2:00 window 10/10. Doubles as thumbnail D | Yes whenever two look-alike subjects appear in one video (animals, dishes, buildings); script: 92's `edit/scripts/make_cards.py` `spot()` |
| 91 | City "postcard" title card (`card.image` mp4, pure ffmpeg, no renderer change): vintage "Greetings from SAN DIEGO" with airmail border + postmark; each Impact block letter is a live window onto a different shot of the day (carrier, tall ship, El Prado, Lily Pond, tower, tacos, Gaslamp, the seafood pot) via per-letter Pillow masks + `alphamerge`, letters fade in left→right (script: 91's `edit/scripts/make_cards.py postcard`; crops must be even-sized for yuv420) | Reads instantly as "new trip, new city" and previews the whole day in 4 s; reviewers: renders cleanly, 0:00 window 9/10 | Yes as the opener of a new trip/city (first episode of a series). **Creator loved it (2026-09-29).** |
| 91 | Day/night split card (`card.image` mp4): the Old Town arrival (4:05 PM) and the dinner arrival (5:30 PM) side by side, the night half wipes in, clock labels + "冬天的圣地亚哥，天黑得好早"; plus food "macro + sizzle": a 1.5→2.3× punch-in on the adobada trompo and a synthesised sizzle sfx (band-passed noise + tremolo, gain 0.35) under the hook/pot shots | Split: a time jump in 3.6 s, windows around it 9/10. Sizzle: subtle, no peak issue (−2.1 dBTP) | Split: yes for same-place/time-of-day contrasts. Sizzle: fine for food beats; keep it quiet |
| 93 | Blueprint line-draw reveal (`card.image` mp4, Pillow only, no renderer change): FIND_EDGES on the graded 4K Geisel Library frame, masked to the building's box, drawn as white lines on a blueprint grid from bottom to top with a scan line, plus a dimension line and architect/year labels; cross-fades to the real frame at 2.9 s, then a myth-check line ("网传《盗梦空间》参考过它？剧组从没证实过") | Reads as "how it was designed" in ~3 s; round-1 window 1:00 scored 10/10, no reviewer issues. Edges pick up foreground trees too; mask tightly | Yes for striking buildings (architecture episodes); script: 93's `edit/scripts/make_cards.py` `blueprint()` |
| 93 | Tilt card as a transition (The Fallen Star): push-in to the house, "平台 5° / 房子 10°" labels, then the whole frame rotates 15° (scale-up ≥ 1.46 so no black corners at 16:9) and hard-cuts to the next place | Playful, matches the subject; reviewers had no complaints. First render showed black corners at a 1.35 scale-up | Yes when the subject itself is tilted/rotated; keep the spin ≤ 1.2 s |
| 93 | "Why" diagram answering the cold-open question (old lighthouse 1855–1891): drawn cliff profile, the beam swallowed by a low cloud, the 1891 lighthouse down by the water, inset of today's real lens shot; the hook's note asks "只亮了 35 年——为什么？" | Gives the episode one open loop; round-1 window 3:30 scored 10/10. Labels must fade out when the inset pops in (they overlapped once) | Yes when the footage has a sourced "why" (history, geology); pair with a hook question. The golden-hour colour ramp was NOT possible: grades are static per shot and a split-shot ramp would step |
| 94 | "Christmas in the desert" title (`card.image` mp4, Pillow only, no renderer change): fairy-light garlands as quadratic curves between the Joshua tree's crown clusters (located on a 4K frame), bulbs switch on along the string and twinkle (per-bulb sine + blurred glow layer), ornaments, title fades in on the sky | Reads instantly as "holiday + desert"; reviewers: renders cleanly, 0:00 window 11/12 with promise. Bulbs need ≥ 36 px cores at 4K or they vanish at 1080p | Yes for holiday episodes; any seasonal decoration drawn onto a located landmark |
| 94 | Rock-shape outline reveal (`card.image` mp4, Pillow only): eased push-in 1→2.4× on Heart Rock, then a parametric heart fitted to the boulder's located 4K bbox draws itself from the notch (pink glow + leading dot), label pops in; the 三连 line is baked into the same card because cards draw no subtitles | Both reviewers: outline sits on the rock; window 2:30 9/10. Fit the shape to the bbox of the real object, and put the push-in target so the object stays centred | Yes for named rocks/"looks-like" landmarks (Skull Rock, faces, animals in rock) |
| 94 | Weather-contrast cut with no rain footage: a neutral "grey" grade + a sourced storm note on the only 12/24 clip, hard cut to the blue-sky 12/25 title | Cheap, clear day change; no reviewer complaints | Yes when a day's weather flips; source the weather fact (news) |
| 95 | Equation-chalkboard title for a university (`card.image` mp4, Pillow only): noise-textured board + erased-chalk smudges + wood frame; "Caltech" (Chalkduster) and "加州理工学院" (HanziPen SC) write on left→right behind a moving mask with a chalk dot at the front, doodled equations/atom, then two sourced facts in yellow chalk (script: 95's `edit/scripts/make_cards.py chalk`) | Reads instantly as "campus / science"; reviewers had no issues with it. Chalkduster lacks ² (draw superscripts by hand); a shutter sfx on it spiked true peak to −0.6 dBTP — no sfx on calm cards | Yes for schools/science places; keep facts from research.md |
| 95 | Museum wall-label cards (`card.image` mp4): eased push-in on the painting's freeze, then an off-white label (Georgia caps/italic + Songti, drop shadow, red rule) slides up beside it — artist, dates, EN/中文 title, then the fact. The Blue Boy label answers the cold-open question ("1921 年 72.8 万美元，当时最贵"); the Pinkie label carries the comment question | Both reviewers: clean and legible; window with the answer 8/10. Size text for 1080p (≥ 66 px Songti at 4K) — the first version was too small | Yes for art/museum pieces and any object with a "label" worth of facts; pairs well with a hook question |
| 95 | Rain-garden "macro" run: 3 punch-ins (1.2–1.8×) with a `macro` grade (saturation 1.3 + `vignette=PI/5`), shots cut on whole beats of a 120 BPM track (`in` chosen so track time at the first shot = in + 2.5 s lands on a beat) | Short (~9 s) and pretty; round 1 made one shot a talking shot (he was speaking under it), which broke the beat grid but kept a fun line. GoPro wide punch-ins read as "detail", not true macro | Maybe — worth it when there are ≥ 3 silent detail shots |
| 95 | Food reveal with a hit (`card.image` mp4 + `sfx/hit.wav` synthesized: pitch-dropping sine thump + noise transient): push-in on the live shot → freeze card: dimmed plate, at 0.35 s hit + white flash + 1.25× snap-zoom + a gold ring bursting from the dish, then label and the 三连 line | Punchy without being cartoonish; hit at gain 0.6 stayed under the limiter (−1.9 dBTP overall). Reviewer: the handheld pull-back vs the digital push-in right before it is "acceptable" | Yes for the one hero dish of an episode; one per video |
| 96 | Sunset countdown timelapse (`card.image` mp4, pure ffmpeg, no renderer change): 110 s of the sun dropping into the sea at 13× (`setpts`), a golden-hour grade that ramps frame by frame (`eq=…:eval=frame` with `min(t/T,1)` on saturation / contrast / `gamma_r` / `gamma_b`), a live "当地时间 下午 4:52:53 → 4:54:37" clock (Pillow PNGs at 10 fps, overlaid) computed from the clip's camera time, ending on a pill "官方日落时间：下午 4:55" (research) and a 1.8 s held frame; followed by a music-off breathing room | The "grade ramp" that LESSONS said static grades can't do works inside a card: the colour warms continuously with no stepping. Reviewers: clean, windows around it 10/10; the camera clock matched the sourced sunset within ~20 s | Yes for any sunset/sunrise/golden-hour clip ≥ 60 s; script: 96's `edit/scripts/make_cards.py sunset` |
| 96 | Passport-page trip stats (`card.image` mp4, Pillow only): a guilloche passport page, 13 ink stamps (one per episode 84–96, circle / rectangle / octagon, worn-ink mask, random tilt) thud in 0.19 s apart with a synthesized stamp sfx (`sfx/stamp.wav`, low sine drop + paper noise) on each landing, then counters roll up (15 天 · 13 集 · 3 个州 · 4 座国家公园 · 约 2000 英里), then the whole-trip comment question in a bar | Reads as a real "trip summary" in ~6 s; reviewers: text fits, thuds land within ±1 frame once the sfx were set to the landing (the stamp lands 0.12 s after it appears). QA caught a wrong count (3 → 4 national parks: a drive-through park from another episode) — check every stat against all episodes' HANDOFFs | Yes for series finales; script: 96's `make_cards.py passport` + `stamp_sfx` |
| 96 | Plane-window end screen (`card.image` mp4, ffmpeg overlay): a drawn cabin wall with a superellipse window (bevel rings, pulled-down shade, glass glint) cut out as an alpha hole; the day's last sunset plays through it with a slow sideways drift; "LAX → EWR · 晚上 10:55 · 回家", "谢谢你，陪我们走完这趟旅程", "订阅一下，下一趟旅行见 →" on the right; the lower right stays empty for YouTube's end-screen elements (18 s) | Calm, clearly an ending, no next-episode teaser needed; reviewers: no issues, end window scored low on novelty by design | Yes for the last episode of a trip (a teaser end card otherwise) |
| 99 | Then/now wipe with a public-domain archival photo (`card.image` mp4, Pillow only): a c.1900–1910 Library of Congress / Detroit Publishing Co. glass negative of the steamer *Horicon* at the Lake George dock, border cropped, sepia-toned; a white slider with a round handle wipes right→left to today's frame of the same dock, labels 约 1900–1910 / 今天, one sourced fact bar, the credit on the card (script: 99's `edit/scripts/make_cards.py thennow`) | Reads in ~4 s and gives a silent 50 s stop a story; a research sub-agent found + downloaded the TIFF/JPG with the rights line in one pass | Yes when a place has a PD photo from roughly the same spot; credit on screen + in the description |
| 99 | Farm-stand receipt that prints line by line (`card.image` mp4): thermal-paper strip grows out of a printer slot over a blurred frame of the store, one line per 0.42 s, total in red, then a worn-ink stamp thuds in; titled 示意 with the sources (audio, scale, the farm's 2024 page) | A natural end-of-day summary for any shopping/market/farm stop; only verified numbers (a 4K crop of the scale read 6.92 lb) | Yes for purchases/markets; never invent line items |
| 99 | Vintage fruit-crate-label end screen: cream label, red/green rings and banner, drawn cherries; the day's footage plays in the oval window; thank-you + playlist line upper right, lower right clear for end-screen elements | Calm, clearly an ending, themed to the episode (like 96's plane window) | Yes for trip finales; theme the frame to the last episode |
| 98 | Live river mini-map as a picture-in-picture inset (new renderer feature `pip`: framed still/animation/second clip over a shot for [t0, t1], white border, alpha fades): the real OSM river line (put-in → take-out), a red dot easing from mile a to b and an "约 X 英里 / 17" header, shown top-right for ~5 s at each chapter (launch, lunch, gorge ×2, float, railroad bridge, take-out). Miles are anchored on verified landmarks (the rail trestle, the take-out) and interpolated by moving time, labelled 约 · 位置按时间估算 | Turns a long run of same-looking POV rapids into a journey with visible progress, without cutting away from the action; pips cost ~1 min to render (Pillow → 1000×800 mp4) | Pending review — yes for any long single-route day (rivers, hikes, drives, boat trips) |
| 98 | Real-data explainer card: 11 days of USGS 15-min river-flow data (public domain) drawn as a self-drawing line, the dam-release pulses on Tue/Thu/Sat/Sun ticked, "我们这天" boxed — answers "why are there rapids in July?" with the day's own data | Research found the gauge; one Pillow card, no renderer change | Pending review — yes when a public dataset explains the place (tides, flow, snow depth, crowds) |
| 98 | Archival cutaway from outside material: a public-domain Winslow Homer watercolour of Hudson log drivers (1891–92, NGA) dissolving into an 1897 NY State log-jam photo, 3 sourced lines, credits on screen, placed right after the rapids ("一百多年前，这段激流上漂的是木头") | Calm history beat between the rapids and the floating; outside material rule from ep 92 | Pending review |
| 97 | Mirror Lake reflection title (`card.image` mp4, numpy + Pillow, no renderer change): the live beach shot is cut at the located far shoreline; below it the same picture is mirrored with a per-row perspective ripple (wavelength and amplitude grow toward the viewer) that calms from "stirred" to glassy over 2 s; the title letters stand on the waterline so the lake reflects them; the water "rises" to the waterline at the start (script: 97's `edit/scripts/make_cards.py mirror`) | Reads instantly as "镜湖" and as a new-trip opener; 0:00 window 12/12 in round 1. 4K numpy remap costs ~3.5 min per 4.6 s card on a busy Mac. Keep sub-lines clear of the mirrored text | Yes for any lake/water town opener; the name-explains-itself idea generalizes |
| 97 | Archival then → now timeline card: a 1932 PD photo → a real 1980 Miracle on Ice photo (CC BY 2.0, credit on screen) → a wipe with a light edge to today's frame, with a 1932–1980–今天 timeline bar and sourced lines (incl. "中国第一次参加冬奥会"); plus a 1902 LoC photochrom aside after the beach | Window 1:00 scored 10/10; reviewers checked every fact against research.md. Label the "now" tick 今天, not the filming year, when a fact changed since (4 twice-hosts since Cortina 2026) | Yes whenever a place has datable history and freely licensed photos (Commons API gives licence + credit) |
| 97 | Clock route maps on OpenStreetMap trail geometry (Overpass `out geom` → chained ways → dashed route drawn along real trails with a running clock panel), split into an "up" leg at the trailhead and a "back" leg that stops at 6:35 PM "还剩约 1 小时" right before his "走了七个小时" | Gives a 7-hour hike a shape; windows around both maps 9–10/10. The route taken must be confirmed or labelled 示意 | Yes for hikes/walks: default route maps should use OSM geometry now (script: 97's `make_cards.py maps`) |
| 100 | "From above" claim-check card (`card.image` mp4, Pillow only): the guide's spoken "从天上看像一个十字" — the ground shot pushes in and dissolves into a real public-domain aerial photo (USDA NAIP via USGS The National Map `exportImage`, bbox from OSM), rotated so the lawn is level; the academic axis (Sterling ↔ William L. Harkness Hall) and the residential axis (Berkeley College N ↔ S) draw themselves, labelled, then it dissolves back to the next ground shot. Framed "导游说" because research couldn't source the name's origin | QA r1: 9:00 window 10/10; labels needed ≥ 64 px heavy sub-lines at 4K to read at 1080p. Features must be located on a gridded crop of the photo first | Yes whenever someone makes a spatial claim (shape, layout, "from the air") the footage can't show |
| 100 | Real-map route cards drawn from OpenStreetMap (Overpass JSON → buildings/streets/greens rendered in Pillow; day 1 red, day 2 blue on a zoomed campus map, both days on the end screen with the map fading into paper for end-screen space) | Reads as a real place, not a sketch; QA had no issues | Yes: better than hand-drawn schematic maps for city walks |
| 100 | Archival picture-in-picture over the live shot (`pip` with a white-bordered still + baked caption strip): a 1749 Yale College engraving (NYPL, PD) over Old Campus, a 1930 LOC photo of Sterling while the guide's "church" story plays | Cheap and informative; a side-angle archival photo can't be match-dissolved, a PiP works | Yes when the archival angle doesn't match the live one |
| 95/96 v2 | Short edge-tts context lines with no renderer change: each sentence generated separately (numbers/foreign names written in Chinese so Yunxi reads them right: 一九一九, 杜梅茨), edge silence trimmed, `loudnorm I=-18`, placed as the shot's `sfx` plus a caption at the same source time so the SRT carries it. **Since 2026-10-02 that caption is `kind: "note"`** (white = real speech only); the renderer ducks the music under every `tts/` sfx by itself. 95: founder + 120 acres over the garden map, right before her "有这么大"; 96: the Point Dume name typo over the drive down. A sentence can't cross a cut (sfx is per shot): fit each line in one shot, adjusting the drive's speed. Whisper hears the lines word for word (homophones aside) | Pending creator review (voice choice) | Yes for 1–2 facts per episode the footage can't show; keep the creator's own explanation and put TTS only where she isn't talking |
| 95/96 v2 | Thumbnail "sticker" dual outline (two centre-anchored text layers: thick white outer stroke + halo, then thin black stroke) with one red/orange accent word, spotlight via hero `regions` + `shade`, one subject + a small location pill | Art director 8/10 sign-off on both mains. A white inner stroke on white text bloats the glyphs into blobs: inner stroke must contrast with the fill | **NO: creator 10/1, "太丑了、太粗了".** Rejected; use the 94-G treatment (clean heavy type, thin dark stroke 0.012–0.015, soft halo, white + one yellow accent) |
| 99 v2 | "果园图鉴" specimen tags (no renderer change): a small cream field-guide label (`pip` of a 6 s Pillow mp4, top of frame, ~4.5 s) right after each FIRST taste of a new fruit, No.1–5 / 5: round real 4K crop of the fruit, CN/EN/Latin name, one sourced fact only where it adds something, and a red ink stamp with our OWN on-camera verdict (甜/酸/涩/像果酱) landing 0.6 s in with a synthesized two-note marimba sting (`sfx`, gain 0.3) | Turns five repeated "pick → taste" beats into a collection with a visible count; reads at 1080p with ≥ 56 px text at 4K on a 1240-px label. Check each tag frame for faces under it (one had to move off a cap). Script: 99's `make_fieldguide.py` | Pending review — yes for any "tasting several kinds" day (fruit, dumplings, beers, cheeses) |
| 100 v2 | Narration via the new EDL `voiceover` layer (commit 0bd1474): one edge-tts line (Yunxi, −5 %, +4.5 dB) runs from the postcard into the route map; a second over a new 8 s push-in card on the empty hall. Cards draw no subtitles, so the captions are baked into the card mp4s with `overlays.subtitle` and also put as subs on the card shots (they only feed captions.srt) | No cutting at shot ends (a shot `sfx` is trimmed there); music ducks under the line automatically | Pending review |
| 100 v2 | Aerial claim-check card as a full-frame `pip` (w 1.0, border 0) over the guide's own talk instead of a separate mute card, held on its last labelled frame (`tpad` clone) for the whole "横竖…左右…" explanation, back to him for the punchline | Shorter, the picture matches the words; pip can't loop, so pad the mp4 to the span | Yes when a card illustrates what someone is saying |
| 97 v2 | Trip-opener postcard "Greetings from the ADIRONDACKS" (91's per-letter `alphamerge`, 11 letters = 11 shots of both days, per-letter crop centre so a narrow I/S still shows its subject) placed right after a live-voice cold open and before the route map, 3.0 s; the earlier mirror-lake title moved after his first beach line. Director's analytics asked for live voice by 3–5 s and a title by ~10 s: the hook now opens on his own overlook line (lake behind him) instead of three mute notes | Title at 0:11 (was 0:55 to the day card), first voice at 0.3 s (was 30 s). Stills checked before the encode; the 0.3 s frame shows the empty letter shadows (as on 91) | Yes for new trips: live line → 2 notes → postcard (≤ 3 s) → map |
| 98 v2 | Cutting a same-angle POV run (life-jacket rapids 3:42 → 1:41, 8 distinctive takes) instead of decorating it, plus two sourced TTS lines on the `voiceover` layer (why summer rafting exists; the gorge's class-IV stretches). Over loud whitewater the TTS needed +6 dB and the shot's ambience −6 dB before whisper could transcribe it from the mix | 12:58 → 8:52 with every card, inset and payoff kept; no 30 s stretch without a beat. Check a TTS line over noise by ASR-ing the rendered mix, not the clean mp3 | Yes: cut POV runs to the takes that differ; TTS over loud action needs a level check |
| 102 | **Spotlight** (`spots`, new renderer feature d66b964): the frame dims to 55 % except a soft circle with a yellow ring + label on an animal in shade or behind wire (lioness, caracals, tiger, white tiger) | Finds the animal at a glance without a punch-in that would blur a 1080p DJI frame; fades 0.3 s. Place the circle on frames from the actual moment (one ring sat on a cage post until re-aimed) | Pending review — yes for zoo/sanctuary fences and wildlife in shade |
| 102 | Docent-claim check: a guide's wrong number is captioned as "导游说：…" and followed by a note with the sourced figure (cheetah: "72 mph in 10 s" → 0–60 mph in < 3 s) | Keeps the guide's voice and the fun, without repeating an error as fact | Yes whenever a guide/sign states something research contradicts |
| 102 | Trip postcard spanning three episodes: the letters of "SEQUOIA" show shots from all three days (peaches, pupusas, Sherman, Tunnel Log, Roaring River Falls), in the first episode only | Previews the whole trip in 3 s; 103/104 skip the postcard and use only the route map | Yes: one postcard per trip, in its first episode |
| 103 | Tree-ring timeline card: a sequoia cross-section grows ring by ring, dated rings light up (2,300–2,700 years ago, 221 BC, 618, 1879, 1890, 2026), labelled 示意 / 年龄为估算 with the NPS source | Turns "the biggest tree" into "how old is it" with Chinese-history anchors | Pending review — yes for old trees / long-lived things with a sourced age |
| 104 | Terrain cross-section card from public-domain USGS EPQS elevations (60 points across the canyon, river 669 m → peak 3,042 m), hillshade inset shows the line, vertical stretch labelled 示意 | Makes "deeper than the Grand Canyon" visible with real data | Pending review — yes for canyons, passes, climbs |
| 102–104 | **Letter frame (research R9) — rejected before it was built (creator, 2026-10-01):** a 「亲爱的朋友…」 greeting on the trip postcard, 「第二封/第三封」 openers, a 「P.S. …回信告诉我」 card at the finale. He said "亲爱的朋友" feels fake | Never rendered; nothing to remove | **No.** Don't frame episodes as letters or turn the comment ask into a P.S. Comment questions stay in the description / pinned comment (§2b.8) |
| 102–104 | Trip-series day marker instead: 「红杉 & 国王峡谷 · 第 N/3 天」 as a `tag` pill, top-right (`"tag_pos": "tr"`, new), first 3 s of each episode's route-map card; cards can now carry a `tag` (renderer change, `scripts/test_card_tag.py`). One field to remove: clear 左上角地名 on the review page | Small, calm, readable at 1080p; it doesn't touch the cards' own titles (top-left). 102 spans days 1–2, so its tag says 第 1/3 天 at the opening and the existing 第二天 title card covers day 2 | Pending review — yes for multi-episode trips if he likes it |
| 104 | Trip-finale coda: (a) a 3.4 s hold on the last SF night frame (gentle push-in) with one plain closing line as a note (「这三天，从桃园、大猫到巨杉林，最后开进了国王峡谷」, no question); (b) a 9.1 s **photo-print slideshow** (R8): 6 graded 4K video stills from all three days drop in as white-bordered prints with handwritten date/place labels (HanziPen SC), slight tilt, Ken Burns on the top print, slow push on the stack (`scripts/photo_coda.py`, generic, `--stills` animatic first); then the 14 s end screen. The last track is back-timed (`in` = 95.44) so the slideshow sits on its last-but-one phrase (dip at 136.0 s) and the end screen gets the final phrase + its natural ending | Animatic caught one real problem: an alpha **fade-in made the incoming print translucent**, ghosting the print below (two labels overlapping). Prints now slide in opaque from below the frame. No photo exports exist for this trip (only DJI clips), so the "photos" are video frames; the windshield afterglow shot needed a crop above the dashboard | Pending review — for trip finales. Ask him for phone photos next time (R8 wants real stills) |
| 95 | **Live review via the page chat (2026-10-02):** about 45 notes in one sitting, mostly captions (ASR words, pronouns, fillers, long cues), takes (keep the best), restored unique shots, no obvious arrows, no dates, outside material that confused (cast photo, an unfamiliar US show), and music mood. Raw-page captions regenerate from `scan/srt` + the EDL, so fix the *raw* srt, not `srt_clean`. Stumble cuts were verified by re-transcribing the joined audio. | All folded into SKILL §2c "Lessons from the 95 live review". |
| 108 | **8-second ride ring timer** (`cards/timer.mp4`, the episode's `make_cards.py` `ring_timer()`, no renderer change): a real bull ride punched in 2×, a top-right ring fills toward the 8 s qualified-ride line from the gate opening and **freezes red when the rider is thrown (≈3.7 s, measured on 10 fps crops)**, then one sourced bar (about a third of pro rides reach 8 s); sets up his own line about the 8 seconds | Reviewer 10/10 for that window; turns a 7 s ride he can't explain on camera into a rule + a result | Pending review — yes for any timed feat (rides, holds, sprints, dives); reuse `ring_timer()` |
| 109 | **Split-flap departure board end screen** (`scripts/splitflap.py`, generic, JSON spec, `--stills` animatic, synthesized flap clicks): rows flap to FROM DALLAS / TO SAN ANTONIO / 约 5 小时 / 下一集 … over the bus-window view, series line under it, lower right kept free | Reads instantly as "departure → next stop"; animatic caught thin Latin glyphs (→ DIN Condensed Bold) and the board hiding the landmark | Pending review — default candidate for any episode that ends on a bus/train/flight hand-off |
| 110 | **Collection tally 动物图鉴 1→13** (`src/editor/tally.py`, via `pip` PNG-in-MOV alpha): each species' first good appearance pops a card (real 4K round crop, No.k/13, CN/EN name, one sourced fact, soft chime), which folds into a riding 「动物图鉴 k/13」 badge; a recap grid closes the section. Plus **voice-stem rescue**: shot field `audio_src` plays a gated Demucs vocal stem so in-car reactions survive without the car-stereo song | Safari windows 9–10/10: 7 min of "another animal" gets a count and a destination. Stems: clean while the song is instrumental; the stem keeps the singer while he sings → ASR the stems and mute those spans | Pending review — tally for any collect-them day (animals, dishes, landmarks); stems whenever music under speech is a Content-ID risk |
| 111 | **Queue clock inset** (`cards/queue_*.mp4` via `pip`): analog clock + digital time + 已经排了 X + a 排队 → 进门 → 点餐 → 开吃 bar, animating between the four Franklin shots' own clip times (labelled 按镜头时间) | A 90-minute wait reads in 35 s with no waiting footage; legible, no caption/face overlap | Pending review — yes for any wait (queues, ferries, lifts, timed tours) |
| 112 | **Speech-synced reveal strip** (transparent 3840×760 PNG-in-MOV via `pip`, w 1.0, border 0): six empty slots; each real floor seal (cropped from his own 4K footage, perspective-squared) pops in on the word he says it, CN/EN name + years; all six glow on "Six Flags" with a one-line origin pill | 1:00 window 10/10; keeps his live talk on screen while adding the information | Pending review — yes whenever someone lists N things the camera can show |
| 100 up | `pip.under_subs` (renderer, 5eede74): a full-frame illustration pip (the Cross Campus aerial card) drawn *below* titles, tags and captions, so the guide's captions stay readable during a 14 s explanation | Fixes "card hides the speaker's words" with no new card; `test_pip_under_subs.py` | Yes for any card held over live talk |
| 100/110 | **Demucs voice stem as the shot's sound** (`audio_src`): a DJ song (100) and a car stereo (110) under speech removed, our voices kept; whisper on the stem and on the mix confirms no lyrics remain. Where the singer sings over the line, the stem keeps the singer, so mute those spans | Clean Content-ID-safe dialogue; ~15 s of compute per minute | Yes whenever music with vocals sits under speech |
| 101 up | **"The real thing" still inset:** the narration quoted a grave plaque that the camera only glimpsed (the plaque on screen was a different one), so a magnified 4K still of the right plaque appears as a pip while the line plays | Picture now matches the words, no reshoot | Yes when a voiceover or speaker refers to something the camera barely caught |
| 104 up | Closing line baked onto the first 5 s of the photo-print slideshow (`cards/slideshow_line.mp4`) instead of a separate 3.4 s held frame, so the finale ending fits ≤ 15 s | Same words, 3.4 s shorter, end-screen space kept | Yes for trip finales |
| 105 up | **"Who is that" portrait inset:** a ring on a portrait on the façade plus a pip naming her (Josefa Ortiz) and one sourced line (her role in 1810), over the creator's own Palacio talk | Weakest window 7 → 9–10/10 | Pending review — yes when a face/statue/portrait in frame has a story |
| 102–112 | **Live-first openings (§2b-data):** the first scene runs live from 0:08, and the postcard and route map follow it at ~0:30–1:00 as the bridge to the next place. The maps' leg animation must still read in order: 112's map moved to 3:05, where its first leg actually starts | Retention data for the new placement is due ~10/20 | Default now, pending the data re-check |
| 113 | **Workflow explainer built as an HTML "keynote stage" rendered frame by frame** (headless Chrome, 2560×1440, `renderAt(t)` pure function of time; scenes keyed to TTS line starts so re-voicing a line re-times its visuals) + time-dilated page recordings + real-clip callbacks + synthesized UI sfx (ticks on step changes, key taps on typing, a chime when the lamp lights) | Two critic rounds + creator review (53 notes) + four independent reviewers; see ep 113 HANDOFF | Yes for any narrated explainer; the stage/recorder scripts live in 113's `edit/scripts` + `edit/stage` |
| 122 | Report card as a through-line: a blank 「出游报告」 flashes after the intro, a small chip stamps each finding in the moment it happens (pip PNG, border 0, + tick), naps counted 1/2/3; the closing card becomes a pay-off. Also: music entry `"xf": 0.08` on a silent section = a hard music stop on the gag + one low note; a missing subject (no turtles) turned into a joke (spotlight 「今日海龟：1只（白色款）」, 「大概在这儿」 ring, 2 s pip of the real one from an earlier episode) | Panel round, awaiting his 审片 | Try again where a day has one countable thread |
| 138 | Plant → payoff with a guide's own words: the termite tunnels explained in the morning ("the anteater follows this road"), then the anteater found the next day over his line "remember the tunnels?" | Viewer and director seats both named it unprompted; an inset of the tunnels plays over the line; creator's review pending | Try when a guide explains something that later appears |
| 138 | Field-guide tally: a small card with portrait, name and one fact as each animal appears, then a grid at the end with "heard only" and "not met" lines | Cards read in ~3 s; the "not met" line keeps it honest; creator's review pending | Candidate for any counting episode |

- **2026-10-20: the cover page (thumbnail/editorial.html) went stale.** 111/112 were re-picked on 10/16 (N2c / D2), but the review page still showed the 10/8 E/H set, and the creator thought the better covers were lost. Whenever a cover pick changes, rebuild the cover page around the current main and its A/B pair, with the compare sheet below. Check this before opening the pages for review.
| 124 | **Neon-sign chapter titles** (`124 edit/scripts/neon_title.py`, no renderer change): the place name as a neon tube over the live shot — dim glass → two flickers → steady glow (filled Hiragino Sans GB W6 glyphs, white-hot core + two Gaussian glows), a thin cyan Latin line flickers on after; full-frame PNG-in-MOV alpha `pip` (w 1.0, border 0, fade 0, fades baked); synthesized `sfx/neon_on.wav` = 100 Hz mains hum + harmonics to 1.5 kHz gated by the same flicker curve + band-passed switch clicks. Paired with a sourced history note (1926, Shanghai's first neon sign on Nanjing Road) | Animatic over real frames read well; keep the text off the landmark (the 外滩 title first sat on the pearl tower → moved to the sky at x 0.27) | Pending review — for night city streets / neon districts |
| 125 | **「昨晚 vs 今早」 diagonal-seam wipe** (`125 edit/scripts/make_wipe.py`, no renderer change): the previous episode's raw night frame and today's dawn frame of the same view, a hairline seam leaning ~14 % sweeps in, holds with both clock labels + one line, then finishes; last night's crowd audio (`sfx`, from the night clip) drains with the seam. Triggered by his own on-camera ask (「可以放一个跟昨天的对比图」). Plus clock tags as a running gag (「太阳迟到 1 / 19 / 24 分钟」) | Panel v1: the street pair's towers sat 27 % apart → read as two places, and the crowd was 6–8 LU under the music. v2: pick a pair whose landmark lines up (check on frames, not memory), hold frames if either clip pans, crowd sfx gain 1.6 → audible (M −11…−14) | Pending review — for any same-place day/night or before/after pair across episodes |
| 126 | **「杭州冰箱贴」 recap** (`126 edit/scripts/make_magnets.py`, no renderer change): his own 99-yuan magnet purchase becomes the ending — six graded frames of the night drop onto a drawn fridge door as photo magnets with a synthesized magnetic clack, as a full-frame alpha `pip` with `under_subs` over his goodbye on the train, so the outro stays ≤ 10 s. Plus a closing-time countdown in the top-right clock tags (10:16 店都关了 → 11:01 夜市该关了 → 11:11 还开着吗？ → 11:15 夜市还开着) | Panel v1: the clacks landed under his words and sat 13–17 LU below the mix (inaudible), and 250-px magnets read as ~47 px on a phone. v2: landings moved into the gaps of his speech, sfx gain ×3.3, door 66 % of the frame width, 300-px magnets. Two 11:xx tags that didn't mention closing broke the thread → reworded | Pending review — for any episode where he buys or collects something that can carry a recap |
| family-hawaii-01 | **Aspect ratio as the story** (renderer `fit`): the day's 85 % vertical Pocket footage stays vertical (snorkel on blur-fill, night on pure black), then the guide's 4K manta clips open to full 16:9 on the music change; plus a vertical **diptych** (fish left, her face right as a `pip`), and a **silent P.S. card** reusing the day's route map with the night's USGS earthquake epicentre | Night footage reads as "only what the light reaches" instead of a defect; a vignette on a pillarboxed shot darkens the portrait's own edges (looked off-centre in QA) — no vignette with `fit: black` | Pending review — `fit` is default for any vertical clip now |

| family-hawaii-02 | **Voyage-log side panel**: a north-up coast card in the empty side of all-vertical footage, a boat dot moving along an offshore track from the camera clock (位置按时间估算), leaving for a music-free sea cave and returning | QA: "reads and helps — the film's only sense of geography" | Pending review — for single-route days with vertical footage |
| family-hawaii-03 | **Live recipe card**: a staff member's English ingredient list becomes Chinese chips popping onto a paper card on each word (no caption for the speaker) | QA: 8/12 items on their word first time; re-time from word-level ASR | Pending review — any spoken list the creator didn't say |
| family-hawaii-04 | **The show we couldn't film, drawn in light**: long-exposure fire-knife rings settling into the poster's layout, a synthesized woody drum, then his verdict over the real poster | v1 drum was 92 % below 150 Hz (silent on phones) — give synth sfx a mid attack | Pending review — for no-filming venues |
| family-hawaii-05 | **One altitude line through the day**: a right-side panel with 海平面 at 0 (below sea at a wreck, 0 m on a beach, a summit climb), numbers only where sourced | Bug: labels shown only at shot ends — hold the label for the whole shot | Pending review |
| family-hawaii-06 | **Day-out report card**: four findings with stills, a stamp calling back an early line, two verified footer lines — the goodbye without footage of it | v1 stamp visible 0.3 s; stamps need ≥ 2 s before anything fades | Pending review — for days with an animal/person you return |
| 127 | **Persistent costume counter** (`127 edit/scripts/make_counter.py` + `counter_pass()` in its build script, no renderer change): a top-right glass pill 「打扮 N」 as full-shot `pip`s (PNG, border 0, fade 0) from his 「目前来看还是没有」 to the end of the night; when a new costume appears it pops for 1.8 s (yellow number + label) with a synthesized wood-block tick; the night closes on a 5.7 s tally card (the 7 costume moments flash 1→8 on 0.4 s beats with ticks, then 「晚上 7:07 还没看到 → 晚上 10:03 看到8种打扮」). Plus a real-sign still inset (`pip`) when the camera only grazed a price tag | v1 used `tag` pills (3.2 s each): both panel seats read them as place tags, ~30 px text at 1080p (captions 44), on screen only 29 s of a 3-min night, and late on the subject — the count never read as a through-line. Persistent + pop + sound + payoff fixed the idea | Pending review — for any "will we find X?" day (costumes, animals, a dish hunt); a count needs to stay on screen, not flash |
- **Overpass down, Python SSL can't reach OSRM (2026-10-20):** every Overpass mirror timed out for an hour and the venv's urllib failed the OSRM TLS handshake. Route map built from OSRM geometry fetched with `curl` (legs as `straight` with the OSRM points as `via`) + US Census TIGER/Line coastline (16 MB shapefile, parsed with `struct`, no GIS libs). Natural Earth 10 m coast is too coarse at 80 km (the road ended up "in the sea"). A one-island view needs routemap's new island mode (a closed coast ring = land, sea elsewhere).
- **Contact sheets: decode keyframes only** (`-skip_frame nokey` in `scan.py`, 2026-10-20). Full-frame HEVC decode of 351 Pocket clips was ~30× slower and saturated the CPU; DJI/GoPro put a keyframe every ~1 s, which is all a 12-frame sheet needs.
- **320-px contact sheets hide small animals on busy ground** (family-hawaii-01): ~8 green sea turtles basking on Punaluʻu's black sand were invisible on the sheet and only caught by the independent QA on full frames. On any beach/reef/wildlife wide, pull one full-res frame before calling it "scenery".

- **2026-10-20: the 111 Short bat_lanes shipped to QA silent for 0–19 s.** `src.editor.trails` encoded with `-an`, and the Short used the trails renders as clips. The integrated −14 LUFS looked fine because the end card carried all the sound. trails now muxes the source audio. **QA for every Short and preview: check per-second momentary loudness (ebur128 metadata) for silent stretches, not only integrated LUFS.**
- **ffmpeg writes the display matrix of a rotated clip into a PNG still as an EXIF orientation tag** (2026-10-20, family-hawaii-05): a freeze-frame grabbed with `-noautorotate` from a −180-flagged DJI clip looked upright in PIL but rendered upside down as a `card.image` (ffmpeg honours EXIF on input). Re-save stills through PIL without EXIF (`Image.frombytes(im.mode, im.size, im.tobytes()).save(p)`) and check the card in the rendered preview, not only the still.
- **A Demucs voice stem can lose the speaker where the song is loud** (family-hawaii-04): the stem kept no voice for a clip's first 5 s and left the next 5 s ~15 dB down, so the captioned words sat over near-silence. ASR the rendered stem span and drop lines it can't hear.
- **No narrator that day → no white captions** (family-hawaii-02, a boat tour with only the guide's English): whisper zh on a sample of clips before cutting; let verified yellow notes carry the guide's facts and mute his voice under music. A "silent" moment needs its own clean bed (our own surf, low-passed) — the guide was talking under the planned music-free sea cave.
- **Animated pips with fades: bake the fades into the MOV** when one pip runs across consecutive shots (a per-shot `fade` blinks at every cut).
- **Overpass down again (2026-10-20):** `sessions/family-hawaii/make_osm.py`-style fallback worked for four islands: TIGER coastline (struct-parsed shapefile) + OSRM legs via curl written as a routemap `osm` json; reuse one island coast extract across episodes.

- **A full-frame pip hides top notes and captions (116, 2026-10-21).** A star photo cut in over a talking shot covered its note, which only flashed for 0.3 s during the fade. For a full-frame cutaway while someone keeps talking, set `"under_subs": true` on the pip so captions and notes stay on top. Corner insets that sit low (e.g. the elevation ruler) must also end above ~78 % of frame height, or long captions run under them.

- **Look closer where animals are likely (Na Pali, 2026-10-21/22).** On boat trips, snorkeling and wildlife stops he usually films because something is there — a fin, a fish, a bird. Check those clips and keep/point out the animal instead of dropping "empty water". Don't run exhaustive sweeps on ordinary scenes; use judgment, and look closer whenever a moment might be getting missed.

- **Check live-sound shots for engine whine (Na Pali, 2026-10-21).** A boat clip had a steady harmonic whine (1.5–5 kHz lines on a spectrogram); the creator heard it as a "metallic squeal in the music". Before keeping ambient audio, look at `showspectrumpic` for horizontal tonal lines; mute or replace that sound instead of trimming the music.

- **Label style is a design decision, test it on real frames (124, 2026-11-09).** He called the cream chip + red bar 「太丑」 and its opening line 「bland」. Three designs went onto 3 real frames (night skyline, a blinding neon stall, a dark stairway) at full and phone size: thin-rule Songti caption, frosted glass, big-year numerals. Text with no backing died on the neon frame at phone size, whatever the font; the frosted pane (real blur behind, tint ~60 %) read everywhere and still looked premium. A blind viewer still rated the old cream chip most legible, so legibility alone is not the bar: he rejected it on taste. Comparison images: 124 `edit/qa/labels/`.

- **Time the effect to the speech, not the picture (126, 2026-11-10).** Effects synthesized for a card (clacks, stamps, hum) vanish under on-camera speech: 126's magnet clacks sat 13–17 LU under his goodbye. Read the shot's caption times and land every hit in a gap ≥ 0.3 s; measure the effect's M-loudness against the mix before the panel does.
- **Check every 「听说」 line he says against research before the first preview (126).** Two of his on-camera claims were wrong: 湖滨88 had reopened (he said it closed for good), and 《中国好声音》 isn't taped at the 浙江广电 building. A short glass note that corrects him («其实…») keeps his line and the truth; don't silently cut the line.
- **His on-camera edit requests count (126).** He said 「这段删掉吧，就是在路牌后面删掉」 in 0293: drop the clip and log it in questions.json so he can say what was behind the sign. Grep the transcripts for 删掉 / 不要放 / 别剪进去 at C1.
- **Shop interiors: Demucs all of them at once (126).** One `demucs --two-stems=vocals` run over 39 whole indoor clips took about 2 minutes under the lock. Every shop had a music bed (no-vocals stem −30…−40 dBFS), and at one he said a 许嵩 song was playing. Whisper + VAD on the vocal stems heard only his words, so each shop shot plays its voice stem (`audio_src`). Do this at C5 for every MINISO / supermarket / souvenir-shop clip in the cut.
- **OSM lakes are relations (126).** West Lake is a `natural=water` multipolygon relation, so `routemap` drew no lake until 2026-11-10. `fetch` now also pulls `relation["natural"="water"]` and stitches its outer members into rings (`stitch_rings`, tested in `scripts/test_routemap.py`). Re-run `fetch` on old extracts if a lake is missing.
- **A DJI clip whose −180° matrix is bogus looks upside down only in an autorotated grab (126 0403).** The 320-px contact sheet hid it (a ceiling-mounted crab tank reads fine either way). Put it in `noautorotate` and check one frame of the rendered preview.
- **Subagents stop at the session limit with their work on disk (126):** resume each with SendMessage ("continue exactly where you stopped") instead of starting a new agent; the research and cover agents finished from where they were.
- **A one-night city walk with steady commentary runs long (126: 39 min of raw → 19 min).** Both panel seats independently asked for two episodes. When a first cut passes ~15 min, write the split plan (cut points, each half's open and end) into HANDOFF and ask him in questions.json, but still deliver the one-episode cut.

- **Hotel signs next to a start/finish line give the lodging away (125 C11, 2026-11-10).** A street B-roll shot held a large,
  legible hotel sign for 3.8 s right before his 「又走到了刚刚的起点」; panel and director QA had passed it. At QA, pull full-size
  frames of every shot within ~10 s of a start/finish/「回来了」 line and read the signs. Frame a sign out with a static `zoom`
  (e.g. 1.7, `y` 1.0 keeps the street and drops the upper storefronts) instead of cutting the beat; list other hotel signs seen in
  passing in one `questions.json` entry ("is one of these yours?") rather than cropping every skyline.
- **Diff the whisper-on-vocal-stem segment list for uncaptioned lines, not only the captions (125 C11).** A complete line at a
  shot's tail (「现在要继续去下一个景点」) played under no caption through two caption passes; Demucs on the mix + whisper large-v3
  (VAD) heard it, and Qwen's word times had it. Any whisper segment ≥ 1 s with no caption within ±1 s is a lead: caption it
  or trim the shot.
- **Punch-style Short captions wrap by width, mid-word (125 Shorts).** Without `\n` a 9-character line broke as 「现在我们来 /
  到了沈大成」. Put `\n` at the phrase break of every punch caption longer than ~7 汉字 and check the phone sheet.
- **A Short's 9:16 crop can't follow a fast pan or a subject that walks past the lens (127 Shorts).** `x` keyframes are
  smoothed, so on a 1 s whip across a menu the window lagged onto the wrong panels, and two costumes that crossed the frame
  in 2 s were gone before the counter popped. Use `"mode": "letterbox"` for such segments (whole frame over the blurred
  fill) and check the 1 fps sheet.
- **Carry a long video's persistent graphic into its Short as full-frame `overlays` (127).** The costume-counter pills were
  composited onto 1080×1920 transparent PNGs (top-right, inside the safe zone), timed per segment from the source counts,
  with the tick as `sfx`; a state that would last < 0.25 s at a cut is skipped (the pop starts at the cut), and the pill
  ends where the closing headline takes the top of the frame. Script: 127 `edit/shorts/build_shorts.py`.
- **Creator 2026-11-10 picked 片头字 note style** (`"note_style": "title"`, warm-white Songti, no plate) over the dark glass pane; it is the default for new projects (mocks + spec: 124 `edit/label_options/`).

- **Demucs lives in `~/.venvs/dmx` (11/15).** CLI `~/.venvs/dmx/bin/demucs -n htdemucs --two-stems vocals -j 2 -o out src/<clip>.wav …` run from `edit/stems/` (sources: `ffmpeg -vn -ac 2 -ar 44100 -c:a pcm_s16le stems/src/<clip>.wav`), one batch under `render_lock.sh`; MPS ≈ 20 s of audio per second. When the creator asks to keep more of a shop / mall / street-performance clip, give the restored speech the voice stem (`audio_src`) — raw audio carries the shop's music (126: 97 stems made after a review restored ~40 shop clips). A stem whose music bed drops < 10 dB (126's 0388) may hold sung vocals: whisper-check it or mute.

- **Restored clips go in capture order (126, 11/15).** When adding back clips during review, insert each one by DJI clip number (= shooting order) inside its section, not "after the anchor the helper agent named": several 126 additions landed before the clips shot earlier (exterior after interior), and the creator caught it (「我记得我是在外面…拍了一些外景…然后再是进这个楼的。你好像把这些颠倒了」). After any batch insert, scan the EDL for clip-number inversions and justify or fix each.

- **An archival photo from the same angle makes the strongest then/now (134, 12/04).** A public-domain 1881–82 Maudslay photo of Tikal Temple I (Wikimedia Commons) matched his own plaza shot almost exactly. A sepia hold → diagonal-seam wipe → his live shot (`134 edit/scripts/make_thennow.py`, Pillow frames, `--stills` animatic, `--hook` 2.6 s excerpt) carried the narration and became cover B 「140年前 / 现在」; a 2.6 s flash of the wipe in the cold open pays the cover off by 0:08. Ask the research agent for PD archival photos of any landmark the episode shows. Label the age loosely (「140年前」, 「约1882年」) when the source gives a range.
- **Never name an animal the frame can't show (134).** He said 「有一只 toucan」 and the 2.7K frame, even zoomed, held only leaves. The note became 「巨嘴鸟藏在树冠里，很难看清」 and the 「大家都在看鸟」 beat turned into an honest joke. Check the bird/animal on full-res frames before a species note, a hunting zoom or a Short built on it.
- **A clean voice stem can reveal words the mix hides (134 0834).** On a party-boat clip the Demucs stem ASR heard a phrase that might be a personal name where the mix ASR had heard 「下雨 直接跟你打招呼」. Skipped that span. When you put a shot on a voice stem, re-transcribe the stem and read it for names before captioning.
- **ElevenLabs from Python urllib: 403 with the default UA / a 192 kbps `output_format` on a pay-as-you-go key (12/04);** `mp3_44100_128` + a curl-like User-Agent works. The key can't list models (`models_read` missing): test with a 2-character call instead.
- **Agent shells: the aliased `ls` can hang for minutes in some project folders** (two 120 s timeouts on 12/04). Use `/bin/ls` in scripts.
- **Narration needs on-screen text (134 QA1).** Superseded 12/04: the renderer now subtitles every narration line from `tts/<id>.json` (light blue). Keep the sidecar; never repeat the narration as a yellow note.


- **Place/time `tag` strings must not start with 📍/⏰ (132, 2026-12-04).** The title-style tag draws its own pin/clock icon, and Songti has no emoji glyph, so 「📍 安提瓜」 rendered as pin + tofu box + text in all 7 tags; both panel seats and QA caught it. Write the bare text (「安提瓜 Antigua」「早上8点半」); the renderer picks the icon (`is_time_tag` matches 点).
- **A running counter of a natural event (132, Fuego eruptions).** What the panel fixed on v1: count only what the camera shows and say so (「镜头里拍到13次」, not 「看到14次」 — he also says it erupts every 20 min, so a small total reads wrong); land every pop's sound in a speech gap (QA found 5 of 14 rumbles masking his words) and keep it ~0.3 gain; hide the pill during unrelated stretches (meals, descent); drop events that bunch up (three pops in 12 s right after 「20分钟左右喷一次」 looked fake); never let a top note share the top-right with the pill. Derive the pips after `tighten` (132 `build_edl.py --derive`), or skips shift every pop.
- **Night lava on a phone (132).** DJI 2.7K night shots of a distant crater read as a red dot: punch in 1.5–1.7× on the crater (static `zoom`), and lift quiet night ambience +6…+10 dB (gasps at −20 LU under the cut read as a frozen video). Re-using the cold-open shot later needs a tighter framing or it doesn't land twice.
- **Narration captions from ElevenLabs (132).** The renderer now subtitles narration from `tts/<id>.json`; when the caption should show digits but the voice said Chinese numerals, map the spoken character alignment onto the display text with a character diff (132 `scripts/vo_sidecars.py`) and keep `spoken_text`. Fewer commas in the display text = clause-sized captions (the renderer splits at every comma; 「1541年」 alone on screen looked broken).
- **Full-frame pips need a black base (135).** A photo or map laid over a hidden clip with `pip` (`w: 1.0`, `under_subs`) flashes that clip during every pip fade (QA caught a day-2 ferry and a companion's face inside a day-1 night map). Give the base shot a `"grade": "black"` (`eq=brightness=-1:contrast=0`) so fades dip through black, and set `fade: 0` between consecutive pips.
- **Never bake a credit into a Ken Burns plate (135).** The push-in cropped 「…CC BY 2.0」 to 「CC BY 2.」. Render the plate clean and put the credit on its own transparent full-frame PNG pip above it (static, ≥ 54 px at 4K, soft dark plate).
- **A camera ban can be the episode's hook (135, ATM cave).** He walked out saying 「不允许拍照…所以我们就没有拍」; credited Wikimedia CC photos (pre-ban, 2010) + 4 narration lines filled the gap honestly and became the open-loop Short. Ask the research agent for CC/PD photos whenever a site forbids filming.
- **Narration captions no longer split Latin names (135).** `_vo_chunks` cut 「Benque Viejo」 into 「Benq | ue Viejo」 when it split a long clause evenly; the split now moves to the nearest boundary outside a Latin word or multi-word name (`scripts/test_vo_captions.py`).
- **When he corrects himself on camera, keep the correction, not the first take (135 0972).** 「鸡肉、猪肉和虾肉」 → seconds later 「鸡肉、牛肉和虾肉」: the second take is the fact, even if a trip note says otherwise; flag the conflict in HANDOFF.
- **`sed` with a project path that contains `&` (136, 12/04).** Templating a sibling's script with `sed 's#old#'"$NEW"'#'` where the new path is 「136 - Green Iguana & Chocolate」: `&` is sed's whole-match token, so the old path was spliced into the middle of the new one and the first TTS call created a stray `~/Desktop/136 - Green Iguana /…/131 - Antigua/…` tree. Template scripts with Python `str.replace` (or escape `&`), and check the written path before the first run.
- **A recipe that builds up on screen (136, AJAW hot chocolate).** During a tasting where ingredients are added one by one, a small list on the right grows with each shot (「玛雅喝法」 可可+水 → 牛奶 → 多香果 → 蜂蜜; then 「店里的喝法」 肉桂 → 糖 → 香草 → 盐), newest line in champagne, the rest warm white, Songti like the notes. Made as full-frame transparent PNGs (`edit/scripts/make_recipe.py`) laid as `pip` with `w: 1.0, border: 0, under_subs: true` per shot — no renderer change needed. It turns ten 3-s "and now add X" shots into one readable process.
- **When the guide's number has no source, keep his line and add the true figure (136).** He relayed 「一个果实里面有20到30个可可种子」; sources say 20–60 → a top note 「其实一个可可果里有20到60颗豆」 over the same shot. Where a claim is unsupported and wrong-sounding (iguana jowls 「像骆驼的驼峰储存脂肪」, release at 「4到5岁」 vs the project's 1–2 years), drop the line and let narration say the sourced fact over the same picture (the cheek scale = 鼓膜下鳞, purpose unknown).

- **Check what he is really doing before writing a payoff note (133).** The rooftop 「不能再拍了」 clip sat between the plantain-ball lesson and the dessert, so the cut called it plantain; the pale yellow disc and the very next clip (tortillas on the comal) said tortilla. Read colour/shape at full size and the next clip before a note or Short claims what the action is.
- **Dialogue levelling undoes small `gain_db` lifts (133 QA).** The leveller measures after `gain_db` and pulls a shot back to the edge of its ±3 LU band, so +2…+3 dB on quiet rooftop teaching did nothing (still 5–6 LU under the market talk). To lift a whole quiet section, set each shot's gain so it lands near the speech median (+4…+10 dB, capped).
- **Re-listen to every regenerated TTS line (133).** Regenerating an ElevenLabs line with the same text changed 「煎过」 into something both whisper models heard as 「坚果」; rewording (「下锅煎」) fixed it. A line approved once is not approved after a re-roll.
- **`render_lock.sh` with ONE argument went through `sh` (133, fixed 1ba340c).** perl's one-argument `exec @ARGV` is a shell command, so a script path containing spaces failed with exit 127 and the queued job silently did nothing. Fixed with the block form; still check a queued job's log, not only its exit code.
- **Route map across two days (133):** routemap leg mode `"none"` draws no line between the last stop of day 1 and the first of day 2 (the next pin still pops), so an overview never shows a road nobody drove.

- **Check the creator's practical tips against the operator before putting them on a card (137).** He asked for narration
  of 「坐右边，只有右侧能拍得最清楚」; the airline's own tour page says the plane circles twice to port and twice to
  starboard. The card became 「我们坐右边」 (his experience) with the airline's line under it, and the narration says both.
  A big imperative title over a contradicting caption still reads as a contradiction (viewer seat) — word the title as
  experience, not a rule. **Update (creator, same evening): he confirmed it circled both ways, 「坐哪边没关系」 — so when the
  operator's fact contradicts the tip, lead with the fact (「坐哪边都可以」) and keep his on-camera line as said.**
- **Waiting on a background job: `kill -0 <pid>` in a loop, never `pgrep -f <name>` (137).** The waiter's own shell
  command line contains the name, so `until ! pgrep -f make_assets.sh` never ends; two waiters hung this way.
- **Route map that returns to its first stop (137):** listing the start again as a last stop draws pin ⑤ over pin ①.
  Keep the outbound stops only and draw the way back with `"flight": {"from": <last idx>, "to": [x, y], "style": "arrow"}`
  (frame fractions of the start pin, read off the preview jpg).
- **A section's music onset decides whether a reveal lands (137 panel).** The Blue Hole appeared 16 LU quieter than the
  10 s before it (the new track started from its intro while the old one had crossfaded out, flight shots muted). Start
  the reveal's track a few seconds before the reveal with an `in` whose first swell lands on it, and give muted flight
  shots their own cabin sound as a low bed (`audio: ambient`, `gain_db: -6`) instead of music-over-silence.
- **Trip finale slideshow (137, trial from the SKILL):** one still per episode, copied read-only from each sibling's
  `thumbnail/editorial_src`, 1.5 s each under his own goodbye line, then a 6 s series card (room for end-screen
  elements). 1.1 s per photo was too fast to read the place labels (director seat); labels over bright sky need a
  feathered dark plate.
- **A card animation shorter than its card loops (136 QA r2).** The route map was shortened to `dur` 6.0 for a longer final hold, but the card stayed 8.5 s, so `render` looped `route.mp4`: the finished map showed for ~1 s, then the route started again and faded out half-drawn. Pad the clip to the card length (`ffmpeg -vf tpad=stop_mode=clone:stop_duration=<s>` → `route_hold.mp4`) or make the card exactly the animation length; check the last 3 s of every map card on the preview.

- **What his raw-footage review asks for, in general (2026-12-06, from reviewing the Guatemala+Belize raws):**
  - His notes are almost all "keep more": when he points at a clip it is usually one the cut dropped or trimmed for
    pace (a check-in line cut off, a quiet window shot, a short island-hop clip). Panel/QA trims made for "pace" are
    the first thing to undo; a dropped clip he marks means the whole clip, with its sound.
  - When he asks for a graphic at a spot (a route map "here"), put it where he pointed, even if the playbook would
    place it as a recap elsewhere; one map in the right place beats two.
  - "Explain more" means narrate quiet aerial/scenery stretches with sourced facts, not only the scenes where he
    asked on camera; restored quiet shots are the natural place for an extra line.

- **More of his raw-review taste (2026-12-06, second Guatemala+Belize episode):**
  - 「这段可以多留一点」 = extend that shot; 「这个clip可以留着」 = the whole clip with its sound. A talking clip used only as B-roll counts as dropped: he wants it as its own shot, speech and captions included.
  - Shots of him or his travel partner walking, climbing, eating or posing are content, not transit. Keep them longer than the pace rules suggest.
  - Hard-to-see animals: keep the clip and mark the animal (arrow, ring or spotlight at the place he points). If the animal can't be shown at all, shorten the clip rather than dwell on empty leaves.
  - Cut his fillers and restarts out of the audio, not just the captions: 「然后呢」, a stray 「今天」, the first half of 「我们到…我们到了」. When he repeats a line several times (narrating a drive), keep only the last one.
  - Context he knows but viewers don't (still sore from yesterday's hike, so walking slowly) goes on screen as a short note at that moment.
  - A sign naming the region (「Yo ❤ Petén」) is a cue for a locator map + one narrated line on where the region is.
  - Small practical lines (spending the last of the local currency) are keepers.
  - Every episode ends with a next-episode teaser: one line plus 3–4 quick cuts from the next episode's raws (≈1.5 s each).

- **Third round of his raw-review taste (2026-12-06, a wildlife + class episode):**
  - Focus beats wording: a good line on a soft, out-of-focus shot goes (「镜头对焦虚了」), and a clip's blurry first seconds are trimmed off even when the rest stays. Check sharpness at the in-point of every kept shot.
  - A restriction on close shots of his travel partner is about her face, not her presence: with sunglasses on, her medium and close shots are welcome (「戴着墨镜就可以多留点」). Re-check such restrictions shot by shot instead of dropping whole clips.
  - When he doubts his own on-camera explanation (「不知道是否准确」), verify it and say so on screen either way: a calm confirming note (with the one-line why) is as welcome as a correction.
  - Lines the ASR garbled are not lost: he remembers what he said (「我们从 iguana 那边出来了」, heard as 「…危地马拉…」). Keep such a line's audio in the rough cut and flag it, rather than cutting it for an unreadable transcript.
  - Guide talk he points at gets its translation and, where it helps, a fact note at the same moment (what the animal eats, why it climbs); a long English stretch can stay with captions on its key sentences.

- **Raw-footage review taste (133 素材审片, 2026-12-06; 36 notes, almost all "keep more").** What he restored tells how he reads a rough cut:
  - 「这个 clip 可以留着」 means the whole clip, not its best seconds. Short establishing or in-between clips (walking into the market, someone carrying a basket on her head, a plate piled up on the griddle, the tomato stall before the line) are part of the day for him; a rough cut that keeps only "talk + payoff" feels thin.
  - Any clip that shows him or his companion (face, hands at work, eating, a shy look at the camera) stays; he asked why a clip of himself had been dropped. Check every 未用 clip with a person of ours in it before calling the cut done.
  - A guide's hands-on demonstration is the essence of a cooking class: keep the whole technique (holding, turning, how deep to cut, the result) even when it runs past a minute. The guide's backstory around it can be cut, but then a note must say what he was talking about.
  - While a guide explains, add short notes that state the point in plain words (where to cut, what the ingredient is, which label says what); he wants more of these, not fewer.
  - Things he and the guide name on camera but couldn't identify (a dish, a plant, a label) are worth researching and naming on screen, even when the answer comes later as a re-hook.
  - Every episode ends with a next-episode teaser: one line plus a few real shots of the next episode, not only a text card.
  - Quick flash montages cut on the music's beat are welcome, but only with shots that appear nowhere else in the film, and placed where they lead into a place (an opener or a section start), never as a recap after it (creator, 133 cut review 2026-12-07: he cut the 1-s market recap because it repeated shots already shown and came after the market).

- **Fourth round of his raw-review taste (2026-12-06, a border + ruins episode):**
  - Two takes of one fact are not "first = mistake, second = correction". He kept 「鸡肉、猪肉和虾肉」 and called the later 「…牛肉…」 take his slip. When two takes disagree, keep the one the trip notes or the frame support, and flag the other in HANDOFF instead of guessing which is the fix.
  - When he marks a clip that contains one of his on-camera instructions to the editor (「我们可以在网上找一个…的图片」) as 「这个clip可以留着」, keep the instruction line too and fulfil it right there: the photo appears on screen as he asks for it.
  - A box he draws on a raw frame is a place to look: push in (zoom ~1.7–1.9×) on that spot over the seconds around his timestamp and hold, instead of a note that says the animal can't be seen.
  - Outside photos or clips about a place we couldn't film stay near 10 s; the rest of the explanation goes over our own footage or is dropped.
  - When he says a guide's talk can be replaced (「画面留着，讲解换你的」), keep the guide's whole shot, mute it, and narrate what the guide or the board covers (e.g. the periods read off his timeline board).
  - A word he supplies in review for a garbled line (「这里是占星的」) is the caption for that line; keep the shot's picture even where another line in it stays unclear (mute only that stretch).

- **Fifth round of his raw-review taste (2026-12-06, an overnight-hike episode that was cut the hardest: 78 notes, ~55 of them "keep more").** Why the first cut lost so much, and what to do instead:
  - A rule he gives about one line is narrow. He banned the explicit "come here and ride a horse" recommendation; the first cut also dropped four factual lines about riding (we arrived early because we rode) and he restored all of them. Cut exactly what he names, keep its neighbours.
  - Panel and QA advice to trim "setup" and "logistics" for retention (meeting point, loading the van, paying, renting gear, the guide introducing himself, breakfast boxes, room assignments) is the opposite of his taste. The process of a trip is content to him; trim inside a clip, never drop the clip. His keep-more notes override a panel's pacing cuts.
  - A natural event keeps its whole arc. He asked for an eruption clip to run "until here, that's one complete eruption" (start, peak, fall-off) and restored the two "most spectacular" stretches that had been skipped as repetitive. Count and pacing devices must not cost the event itself.
  - Ambient-only clips with life in them stay: a dog barking at a rest stop, a parrot in a courtyard, a 360° pan of the camp, the camera on its tripod waiting, crowds on the trail. Keep the natural sound too (he asked to keep the bark).
  - No captions that put words in an animal's mouth or label his joke (「（替狗说）」, 「好香」「好鲜美」). Keep his playful audio, uncaptioned or captioned only where it reads as his own line.
  - A slip he corrects on camera (「一杯热的咖啡，哦不对，热的巧克力」) is cut back to the corrected words, audio included.
  - A new day gets a real transition (a short Day 2 card), not only a title over the first shot.
  - Time spent is a story point on hikes and long transfers: put the up/down (or door-to-door) durations on screen, worked out from the camera clock and checked against the clips.
  - Unclear speech of his or his companion's is not a reason to drop a clip: keep it uncaptioned (「这段不用字幕，就拍下山」).

- **AI narration never fights the live sound (creator, 2026-12-06, watching 131: 「非常 conflicting」).** Under every narration line, mute the shot's own sound (speech and background) unless what was said there matters; then keep that speech and move the narration elsewhere instead of covering it. Check every `voiceover` span against the shots it covers (`audio` voice/ambient = conflict). When a clip starts with a line worth keeping, split it: the line on `voice`, the rest under the narration on `mute`.
- **The first 3 seconds must be steady (creator, 2026-12-06).** Viewers who open on a shaky handheld shot feel dizzy and tap 「不想看」. Measure it (phase correlation between frames of the preview's first 3 s, < ~1 px/frame at 480 px wide reads as steady), and replace an obviously shaky opening shot with a steadier one or a held frame.
- **AI narration never fights the clip's own sound (creator, 2026-12-06, watching 131).** Under every narration line, mute (or push below audible) the shot's own sound and background, as long as what we said there doesn't matter (「路上卖水果」-type lines can go); if our own line is meaningful, keep it and don't narrate over it. Check every narration span against the shots under it after tighten (132 `build_edl.py --derive` mutes ambient shots under a narration line and lists any speech shot it overlaps).
- **The first 3 s of a film are never a shaky handheld shot** (viewers feel sick and tap 「不想看」). Measure the opening shot's frame-to-frame motion; if it is visibly shaky, use a steady shot or a still frame there.
- **AI narration never plays over live sound (creator, 2026-12-06, from the 131 review: 「非常 conflicting」).** Wherever a
  narration line plays, mute the shot's own sound and background (engine, street, chatter) or pull it inaudibly low.
  Only when what we said on camera matters does the live line stay, and then the narration moves off it, never on top.
  Implement it in the build step, not by hand: split a talking shot at the end of his line so the narration starts on
  the muted remainder, and run a pass that mutes every ambient shot overlapping a voiceover interval.
- **No handheld shake in the first 3 seconds (creator, 2026-12-06).** Viewers who get a shaky opening leave or press
  「不想看」. Check the opening's global motion (phase correlation on 480-px frames: jitter well under 1 px/frame is
  fine) and swap a shaky open for a steady shot or a still.

- **No handheld shake in the first 3 seconds (creator, 2026-12-06).** Viewers who get a shaky opening leave or press
  「不想看」. Check the opening's global motion (phase correlation on 480-px frames: jitter well under 1 px/frame is
  fine) and swap a shaky open for a steady shot or a still.

- **Narration never fights the clip's own sound (creator, 2026-12-06, after 131: "非常 conflicting").** Where an AI narration line plays, mute the shot's original sound and background (or duck it to inaudible) when what was said there doesn't matter ("路上卖水果"). If our own words there carry meaning, keep them and don't narrate over them. In practice: split a talking shot at the end of its last meaningful line, keep that part as voice, and make the narration part `audio: "mute"` (music carries); ambient-only narration shots are muted too.
- **Every place tag is bilingual (creator, 2026-12-06, watching 137).** A place, airport, restaurant or site label on screen (top-left tag or anywhere) carries both the Chinese and the original/English name, never Chinese alone (and never English alone): 「San Ignacio 圣伊格纳西奥」, 「Crave 餐厅 Crave House of Flavour」, 「危地马拉 → 伯利兹边境 Guatemala → Belize」. Grep every `tag=` in the build step before rendering.

- **A first-pass ASR can silently translate and mis-time a line (ep 140, 2026-12-30).** In a clip that opens with a guide's English, the first model wrote the creator's own Chinese sentence as English and put it 5 s too early; the cut then kept the wrong speaker under a confident caption and threw the real line away as "silence". Before QA, run `src.editor.xcheck "<project>" clips <stem> …` on every bilingual talk clip and on every shot with a `skip` ≥ 1.8 s, and read the second model's raw text for the skipped stretch. It also found a line of his cut as a pause.
- **Two models that disagree on a word: caption only the part both hear.** Never keep the nicer guess.
- **A clip shorter than its card shot loops back to frame 1.** Export teaser clips at least 0.3 s longer than the shot, and keep a covering photo's `t1` just past the next skip, or a few frames of the shot underneath flash through.
- **When the light (or any visible event) and the sentence about it are seconds apart, move the sentence, not the picture,** and say so in HANDOFF. Lights off → black → a flashlight click works as the bridge to the next-episode teaser.
- **A phone close-up replaces a dark digital zoom only when the pose matches;** overlaid at the same moment it reads as the camera pushing in. Bake such cards before queueing the render.
- **Clean cover type:** one colour, no stroke, Futura Bold word + one PingFang line, on a part of the photo that is already calm. If a vertical photo needs room for type, extend only its out-of-focus background by mirroring its own edge with rising blur; a pasted blur panel shows a vertical seam.

- **Photo cards draw no captions or diary text, and nothing warns you (ep 142, 2026-12-30).** A still used as a `card` under a narration line lost two subtitles, and another lost its diary line and sat silent for 4 s, because the music only started on the next section. Make the photo a short 4K clip whenever words run over it, and start the next section's music on that shot. `src.editor.lint` now warns about diary text over a card.
- **Check the silence list and the 2-s contact sheet again after every EDL change, not only after the first render.** Both faults above came in with a fix made after QA round 1.
