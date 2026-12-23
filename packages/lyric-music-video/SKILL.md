---
name: lyric-music-video
description: >-
  Produce a full lyric music video for an AI idol / virtual artist from a song file plus character images, using Cremi (gpt-image keyframes + Kling image-to-video) and a local ffmpeg pipeline: 16:9 YouTube master, 9:16 version with platform-safe lyrics, and ~30s vertical Shorts/Reels/TikToks re-cut from the same clips. Use this whenever the user wants a lyric video, official lyric video, visualizer, "MV like this reference", music video for their AI idol / AI singer / Suno track, or vertical Shorts/Reels/TikTok cut-downs of a song video, even if they just send an mp3 + a character image + a YouTube reference and say "make something like this". Also use for follow-up edits on such a video: regenerate a shot, change the outfit, restyle lyrics, add transitions, fix lyric timing or overlaps, make the 9:16 safe-zone compliant, or cut Shorts. Also use to see what an idol already has (past MVs, keyframes, clips) or to brainstorm concepts for the idol's next lyric video.
---

# Lyric music video (AI idol)

Turns **a song + a character** into a cinematic, slow-motion lyric video in the style of indie "Official Lyric Video" channels: many short shots of the idol in varied places and angles, gentle movement, big elegant lyrics, soft transitions. The paid work (images, clips) goes through Cremi; everything else is free, local ffmpeg in `scripts/`.

## Example

```text
Make a lyric video for Luna from song.mp3, lyrics.txt and her character sheet.
```

Asks for anything missing and a credit cap, times the lyrics, offers three concepts, then shows every keyframe for
approval before any clip is rendered. Delivers `<Artist>_<Title>_16x9.mp4` and `_9x16.mp4`.

## What's new in v2 (v2.1: fixes after the first real run, 2026-12-08)

Same steps, same rules, nothing new to provide. Everything new runs on its own or is optional:

- **Set up with one command** (v2.1): `python3 scripts/setup.py` makes the skill's own Python env with pinned packages and checks it. See *Set up once* below.
- **A credit cap per video** (v2.2): `credit_cap` in `project.json`, asked for once and recorded with `python3 scripts/credit_cap.py <proj> set <credits>`. `make_keyframes.py` and `make_clips.py` send nothing without a cap (exit 3) or past it (exit 4).
- **Never pays twice** (v2.1): a clip or keyframe submit that gets no clear answer (a timeout) is never sent again by the scripts. They compare the balance, log the credits if they were taken, and say how to get the clip from the user's Cremi Assets.
- **Exact lyric timing** (v2.1): Whisper finds each line, then forced alignment puts its start on the sung syllable (mean error 0.12-0.15 s instead of 0.4-0.7 s on two test songs). Lines it is unsure of are flagged in the table. Voice separation (Demucs) is no longer run on the whole song; if installed it gives a second opinion on the flagged lines only.
- **Cuts on the beat.** Cut times move to the nearest beat (within 0.15 s) when the video is put together. Lyric timing never moves.
- **A first edit made for you** (v2.1): `auto_edl.py` builds the cut list, sections, title cards (or a small artist/title tag when the song starts on the voice) and a Short on the longest chorus from the timed lyrics.
- **Asset library per idol.** Each MV is saved into the idol's own folder: character refs, approved keyframes, clips, prompts and the credits used. At the next brief you see what already exists, so good images and clips can be reused for free.
- **3 concepts first.** Before the shot list you get 3 clearly different ideas, checked against the idol's earlier MVs so locations, outfits and colours don't repeat.
- **ChatGPT as a second creative brain.** If Codex is installed and signed in on this computer, it writes the 3 concepts, critiques the keyframe sheet before you approve it, and suggests lyric fonts. It never makes images or videos and never spends credits. Without Codex, Claude does them instead.

## Set up once (one command; run it before step 1 on a new computer)

```
python3 scripts/setup.py            # Windows, if python3 is not found:  py scripts\setup.py
```

It finds a Python 3.11-3.13 on the computer (the audio packages have no build for newer ones; if there is none it says exactly what to install), makes the skill's own env in `~/.lyric-music-video/env`, installs the pinned packages (`requirements.txt`, about 1 GB the first time, 3-6 minutes; run it in the background) and ends with the doctor. Never `pip install` into the system Python: Homebrew refuses it and the versions would drift. Every script of the skill re-runs itself inside that env, so the commands below stay `python3 scripts/<name>.py`. Re-running setup is safe. The first lyric timing downloads the alignment model once (1.2 GB, no account).

| Part | How | Without it |
|---|---|---|
| Required packages + beat snap (librosa) | `python3 scripts/setup.py` | the steps stop and say to run setup |
| Voice separation (Demucs), optional | `python3 scripts/setup.py --with demucs` | flagged lyric lines get no second opinion |
| Check everything (1-second smoke test, free) | `python3 scripts/setup.py doctor` | |
| ChatGPT through Codex, optional | install the Codex CLI (`brew install codex` or `npm install -g @openai/codex`), then `codex login` with your own ChatGPT account | Claude writes the concepts, critique and font ideas |
| cremi CLI | from cremi.ai (AI Agents), then `cremi login`; the scripts find it on PATH, else `~/.cremi/bin/cremi` | no keyframes or clips |

The doctor also shows whether `cremi` is signed in and the credit balance (read-only, free), and whether Codex is usable.

## What to ask for / expect from the user

| Input | Notes |
|---|---|
| Song file (mp3/wav) | **Ask for it at brief time.** It comes from the user's own Suno account: Cremi has no music generation, so the skill never makes a song. On suno.com: open the song, then the "..." menu, Download, Audio. Copy it into the project as `song.mp3`. |
| Lyrics (text) | Ask at the same time. Suno lyrics with `[Verse]`/`[Chorus]` headers are ideal (copy them from the song page) → `lyrics.txt`. |
| Character images | Portrait and, ideally, a character sheet / turnaround. Upload them to Cremi to get URLs. |
| Style reference (optional) | A YouTube lyric video. Study its shot rhythm, angles, font, transitions. |
| Outfit / vibe references (optional) | Mood images → outfit moodboard test. |
| Timestamped lyrics (optional) | Ask once, in the same message: "if you already have a timed lyrics file (.lrc / .srt / Suno .json), send it too; if not, no problem". suno.com has no button to download timestamped lyrics (checked 2026-12-08: only unofficial third-party tools export them), so do not send the user looking for one: the skill times the lyrics itself (step 3). A file dropped in the project is used to find the lines. |

Deliverables, unless told otherwise: `<Artist>_<Title>_16x9.mp4`, `<Artist>_<Title>_9x16.mp4`, and on request 3 Shorts (~30s, full-screen 9:16).

## Working rules (these came from the user; keep them)

- **Images before video.** Show every keyframe and get approval before spending video credits. Video is ~3x the cost of an image, and a bad keyframe makes a bad clip.
- **One credit cap per video.** With the cost table at the brief, ask the user ONCE for a cap for the whole video and record it: `python3 scripts/credit_cap.py <proj> set <credits> --note "<their words>"`. `python3 scripts/credit_cap.py <proj>` shows cap, spent and left. When a script stops at the cap (exit 4), ask before raising it; never raise it yourself.
- **Reconfirm before spending.** Before any batch of generations, restate what will be generated, how many, and the credit estimate, and wait for a yes.
- **Test variants in ONE image.** Outfit/style options go into a single moodboard image (e.g. 5 looks labelled A–E), not 5 separate generations.
- **Regenerate only what was flagged.** Reuse everything else from the previous cut; the pipeline caches segments so only changed shots re-render.
- **One 16:9 master.** The 9:16 is derived from it by cropping, never generated separately.
- **Natural, slow, simple motion.** Fast running, moving trains, crowds and big smiles look AI-generated. No "smile" action in motion prompts (Kling turns it into a creepy toothy grin). Keep a calm closed-lip expression, or, if teeth show, the lower jaw slightly visible too.

## Models and costs (Cremi)

| Job | Model | Settings | Credits |
|---|---|---|---|
| Keyframes, outfit moodboards | `gpt-image-2.6-sunburst` | quality `high`, resolution `2K`, aspect `16:9`, character sheet as `reference_image_urls` | ~12 / image |
| Clips | `kling-2.5-turbo-pro` | image-to-video (`image_url` = approved keyframe), 5s, 1080p, 16:9 | ~35 / clip |

A typical 3-minute video = ~16 shots: about 16–20 images + 16 clips ≈ 450–700 credits for the first cut, plus re-dos. Get a price quote first if unsure (the API returns a free quote for some models). The account in the reference project allowed **one concurrent render**, so clips must be rendered sequentially: use `scripts/make_clips.py`, never parallel calls.

How to reach Cremi: the `cremi` CLI (on PATH after installing it; older installs live in `~/.cremi/bin/cremi`) or the Cremi MCP tools. Local files must be uploaded with `cremi upload <path>` (the MCP upload tool cannot read local paths). Keyframes and clips go through `make_keyframes.py` / `make_clips.py`, which log every credit and never resend a submit that timed out.

**The timeout rule (all paid calls, scripts or by hand):** a generation call that gets no clear answer (timeout, `Request timed out`, a dropped connection after it was sent) may already be charged, and Cremi keeps rendering it. Never send it again. Compare the balance (`cremi run get_account`, free) with the one before, log the credits if they were taken, and tell the user: the result will appear in their Cremi Assets on cremi.ai. Only "Too many generations" and "Could not connect" mean nothing was sent. A new paid try needs the user's yes.

## Workflow

On a computer where `python3 scripts/setup.py doctor` has not passed yet, run the setup first (in the background while you talk). Make a project folder: `song.mp3`, `lyrics.txt`, `refs/`, `project.json` (schema: `references/project_schema.md`; full worked example: `assets/example_project.json`).

1. **Brief & plan** (no credits). In the first message ask for everything the user has to send: the song file from their Suno account, its lyrics, the character images, and a timed lyrics file only if they already have one (see the inputs table). Then listen to the structure (intro/verse/pre/chorus/break/bridge/outro with timestamps), study the reference video, then:
   - **Library check:** `python3 scripts/library.py list <proj>` shows this idol's earlier MVs, refs, approved keyframes and clips. Point out anything worth reusing (an approved keyframe's `image_url` can go straight onto a new shot at no image cost). First MV for the idol: say so in one line and move on.
   - **3 concepts:** `python3 scripts/creative.py concepts <proj>` → 3 clearly different concepts (locations, outfits, palette, signature shots), each checked against the idol's earlier MVs; anything that repeats is flagged with ⚠. Show them as a short side-by-side, let the user pick, then `creative.py pick <proj> <n>`. Optional inspiration: [treg.to](https://treg.to) can pull trend data (e.g. today's trending TikTok videos) into an agent, but it needs the user's own treg account and charges per call. Only mention it; never sign up for it or call it.
   - then propose, built on the chosen concept, a shot list of ~14–18 shots by section, mixing wide / medium / close-up / macro / low and high angles, indoor and outdoor, day and night (see `references/prompting.md`);
   - 2–3 lyric font/style options (default: "stacked poster", small spaced sans caps + big bold-italic serif payoff). `python3 scripts/creative.py fonts <proj>` suggests 3 from the fonts installed on this computer, each with a ready `project.json` line;
   - the cost table. Show it visually if you can, and get the go-ahead together with a credit cap for the whole video (`credit_cap.py <proj> set <credits>`).
2. **Keyframes.** One 16:9 image per shot with the character sheet as reference, subject centred (it makes the 9:16 crop work). Write each shot's prompt on `prompt` and the character sheet URL(s) in `"image": {"refs": [...]}` (model and quality defaults are in `references/project_schema.md`), then `python3 scripts/make_keyframes.py <proj> --dry` for the count, estimate and balance, and after the yes run it without `--dry`: up to 3 at once, each image's URL goes onto its shot (`image_url`, local copy in `keyframe_file`) and its credits into `credits.jsonl`. Redo a rejected one with `--only N`. A moodboard or any image made by hand: first `python3 scripts/credit_cap.py <proj> check <credits>` (exit 0 = it fits under the cap), then log it with `python3 scripts/library.py spend <proj> <credits> "<what>"`. Before the user sees them, run `python3 scripts/creative.py critique <proj>`: it builds `build/check/keyframes_contact.jpg` and returns keep / redo / check notes per shot. Send the user the contact sheet with those notes folded into your message; regenerate only the rejected ones.
3. **Lyric timing** (free, can run while waiting on images): `python3 scripts/align_lyrics.py <proj> --head 35` (about 30 s for a short song after the first run). Whisper finds the lines on the full mix (or a timed-lyrics file in the folder does), then forced alignment sets each start on the sung syllable. The table ends with how many lines are flagged `<-- check: <why>` (low score, words sung that are not in `lyrics.txt` such as an extra repeat or ad-lib, the search hit its edge). Tell the user which lines to listen to in the preview; fix a wrong start by hand in `timed_lines.json`. Do not say the timing is fine when lines are flagged.
4. **Clips.** Put the approved `image_url` + a slow motion prompt on each shot in `project.json`, run `python3 scripts/make_clips.py <proj> --dry` to show the estimate and the balance, then (after the yes) run it in the background. It is resumable and logs every task id to `clips/log.txt`. Send the user a few clips early if they ask. If it stops with "the submit got no clear answer", pass its message on as it is (whether credits were taken, where the clip will appear); finish that shot with the clip from Assets saved under the printed name, or `--task N=<task id>`. `--only N --resubmit` pays again: only with the user's yes.
5. **Edit.** `python3 scripts/auto_edl.py <proj> --write` fills `edl` (a cut on lyric line starts, one shot per line or two, 2-5 s per shot, shots planned for that section first, a reused shot showing the other half of its clip), `sections` (from the `[Section]` headers, plus intro / break / outro from the gaps), `title_cards` in the instrumental slots (or `"title_tag": true` when the song starts on the voice) and one Short; it never overwrites fields that are already filled (`--force` does). Adjust by hand from there, and set `cx`. Cut times as written: when rendering, each cut moves to the nearest beat if one is within 0.15 s (`python3 scripts/beats.py <proj>` shows the moves beforehand). Lyrics never move. To switch it off: `"beat_snap": false` in `project.json`. Then:
   - `python3 scripts/render.py <proj> preview 14` → ~1 minute 16:9 with song and lyrics. Show it for feedback on transitions/fonts before the full render.
   - `python3 scripts/render.py <proj> all` → lyrics, edit, final 16:9 + 9:16, and check sheets in `build/check/`.
6. **Check before sending.** Look at `build/check/contact_*.jpg` and `safe_zone_9x16.jpg` (red = platform UI; no text may touch it). Look at frames mid-transition too: a broken xfade shows as a flat colour frame.
7. **Feedback rounds.** For a changed shot: new keyframe → approve → set `"version": 2` (or `"clip"`) on that shot → `make_clips.py --only N` → `render.py all`. Only the affected segments re-render.
8. **Shorts** (on request): `auto_edl.py` already wrote one in `shorts`: the longest chorus, 15-31 s, starting on its first line, one shot per lyric line. Add or edit others by hand (a song window that starts on a hook, usually a chorus or the bridge), then `python3 scripts/render.py <proj> shorts`. They are full-screen 9:16 crops (`cx_full` per shot) with lyrics in the safe zone and a small artist/title tag at the top.
9. **Save to the idol library** after each delivery (and after each feedback round, it is safe to re-run): `python3 scripts/library.py save <proj>`. It copies the refs, approved keyframes (local copy + URL), clips, prompts, the chosen concept and the credits log into `<library>/<Idol>/` and updates that idol's index. Default library: `~/Documents/Lyric Video Library`, or set `"library_dir"` in `project.json`.

## Format details that matter

- **Slow motion**: each segment plays the 5s clip at 0.5–0.8x, padded with a held frame if the cut is long. That gives the dreamy pace of the genre and makes 16 clips cover 3 minutes.
- **Transitions** follow the section a cut lands on (`render.py` `fx_for`): soft crossfade/blur in verses; dip to black entering a pre-chorus; white flash + zoom punch entering a chorus; push-wipes inside choruses (zoom punch on every cut of the last chorus when there are two or more); slow fades on breaks/bridge; a warm light leak at intro, breaks, bridge, outro. Transitions are centred on the original cut times, so lyric sync never moves. Override single cuts with `fx_override`. Avoid ffmpeg's `zoomin` xfade (it collapses to a flat colour frame mid-way) and `dissolve` (a random-pixel speckle that looks like a broken file; `render.py` turns it into `fade`).
- **Lyrics**: the lead text is the line minus its last 1–3 words, in spaced caps; the payoff is those last words, big. Long lines auto-shrink to fit. A lyric is cut short rather than overlap a title card. Title cards go in instrumental slots (opening, break, end); a song that starts on the voice gets a small artist/title tag in the corner for the whole video instead (`"title_tag": true`).
- **9:16 master**: sharp 1:1 window around the subject over a blurred, darkened copy, with **feathered top/bottom edges** (the user disliked the hard line). Lyrics sit inside the strictest common safe zone of TikTok / YouTube Shorts / Reels on 1080×1920: top 270px, bottom 670px, right 190px, left 65px clear → text in x 190–890, y 270–1250.
- **Shorts**: full-screen crop of the 16:9 clip (upscaled from 1080p, slightly soft, mild sharpening applied); start straight on the hook (no fade from black), fade audio out over the last 1.4s.

## ChatGPT (Codex) for the creative parts

`creative.py` sends three things to ChatGPT through the Codex CLI when it is installed and signed in on this computer: the 3 concepts, the keyframe contact-sheet critique, and the lyric font ideas. Each person uses the ChatGPT account signed in on their own machine. Codex only returns text: it runs without your Codex settings (so no Cremi connection), with image generation and the shell switched off, in a read-only sandbox, so it can never spend credits. Claude keeps every Cremi call and all the editing.

When the output says `source: claude` (Codex missing, not signed in, or it failed), do that step yourself from the brief file it names (concepts: save them as `build/concepts.json`, then `creative.py check`), and don't mention Codex to the user.

## When things go wrong

- `Too many generations already running` → the plan's concurrency limit; `make_clips.py` waits and retries (nothing was charged).
- A submit timed out / `Request timed out` → see *the timeout rule* above; the scripts stop by themselves and print what to do. Polling a known task id is free and always retried.
- `Missing Python packages` / `ModuleNotFoundError` → run `python3 scripts/setup.py` (safe to repeat), then `python3 scripts/setup.py doctor`.
- Lyrics drift → the alignment, not the edit: look at the flagged lines first, fix `timed_lines.json`, re-run `render.py <proj> lyrics final`.
- Magenta / pink picture → a screen blend done in YUV; `render.py` blends in RGB (gbrp), keep it that way.
- Fonts: the pipeline copies macOS Baskerville + Avenir Next into `fonts/`. On other systems, put any TTF/TTC there and set `fonts` in `project.json`.
- Lyric timing says "no forced alignment": torch / torchaudio are missing (run setup) or the computer is an Intel Mac (no torch build there). Whisper timing is used and every line is flagged.
- Render says "beat snap: skipped": librosa is not installed (`python3 scripts/setup.py`); cuts are rendered exactly as written.

## Reporting to the user

Keep messages short: what is done, what to check (send contact sheets / previews as files), what it will cost next, one question. `make_keyframes.py` and `make_clips.py` log every paid job in `credits.jsonl` by themselves (with the charge Cremi reports, or the balance drop after a timeout); log anything made by hand (moodboards) with `library.py spend`. The library keeps the total per MV, so "how many credits did this use?" is `credits.jsonl` summed.
