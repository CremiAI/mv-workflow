# Package `lyric-music-video` (optional)

Lyric video for an AI idol from one song + character images: gpt-image keyframes + Kling clips through Cremi, edited
with local ffmpeg (16:9, 9:16 with text-safe lyrics, ~30 s Shorts). Agent workflow: [SKILL.md](SKILL.md). Package
version: `VERSION`.

This skill is also distributed as a standalone `.skill` file (a zip) that people install into their own Claude Code,
outside this repo, so its `description` does **not** start with the gate sentence "Use only when working in the
cremi-mv-workflow repo" like the skills in `.claude/skills/`.

## Enable in the repo (optional)

```bash
python3 -I scripts/packages.py enable lyric-music-video    # link into .claude/skills/lyric-music-video (gitignored)
python3 -I scripts/packages.py disable lyric-music-video   # disable
```

Money: the skill calls Cremi from its own scripts (`make_keyframes.py` calls `cremi image`, `make_clips.py` calls
`cremi run generate_video`), under the same kind of credit cap as the rest of the repo (v2.2): `credit_cap` in the
project's `project.json`, set once with `python3 scripts/credit_cap.py <project> set <credits>`. Both scripts stop
before sending anything when there is no cap (exit 3) or when the batch would go over it (exit 4). Spent credits =
`credits.jsonl` (the package's scripts) + `spend-log.jsonl` (an image made by hand through the repo gate
`.claude/skills/mv-make/scripts/cremi-spend.py <project> -- cremi image …`, which counts both files too). The other
money rules are in SKILL.md (confirm again before every batch; a submit that timed out is never sent again, v2.1).
The package's Python runs in its own environment created by the package's `scripts/setup.py`
(`~/.lyric-music-video/env`), not in the repo's `.venv`.

## Repackage as a `.skill` (same layout as the original)

```bash
python3 -I -c "
import os, zipfile; src='packages/lyric-music-video'; out='lyric-music-video.skill'
with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
    for d, ds, fs in os.walk(src):
        ds[:] = sorted(x for x in ds if x != '__pycache__')
        for f in sorted(fs):
            if f in ('VERSION', 'README.md') and d == src or f.endswith('.pyc') or f == '.DS_Store':
                continue
            p = os.path.join(d, f); z.write(p, os.path.join('lyric-music-video', os.path.relpath(p, src)))
print(out)"
```

## Changes in v2

The steps, working rules and workflow stay the same. There is nothing new you **have** to provide: the new parts run on
their own or are optional.

### v2.2 (2026-12-22) — a credit cap per video

`make_keyframes.py` and `make_clips.py` now refuse to send anything until the project has a `credit_cap` (Claude asks
you once, with the cost table), and stop before a batch that would go over it. `python3 scripts/credit_cap.py <project>`
shows cap / spent / left. Older projects open as before; the first paid step asks for the cap.

### v2.1 (2026-12-08) — fixes after a real test run (329 credits)

A test run done the way a non-developer would do it found 5 things to fix. All 5 are fixed, without spending any
credits to test them:

1. **Never pay twice for one clip.** In the test, a clip submit hung for 5 minutes and had already been charged 35
   credits; the script assumed a network glitch and submitted again. With enough balance that would have cost 70
   credits for 1 clip, and the first clip would have been abandoned. Now, whenever a submit (clip or keyframe) gets no
   clear answer, the script **stops**, compares the balance before/after, logs the credits taken in `credits.jsonl`,
   and tells you where to get the clip: Cremi still finishes the render and leaves it in your **Assets** on cremi.ai.
   It only submits again when you agree (Claude will ask). Keyframes now have their own script too
   (`make_keyframes.py`) that follows the same rule and logs the credits.
2. **One-command install.** The test got stuck at step 0: missing libraries, macOS blocking `pip install`, a Python too
   new to install the packages, a library release that broke lyric transcription. Now there is one command, and Claude
   can run it for you: `python3 scripts/setup.py`. It finds a suitable Python (3.11–3.13; if there is none it says
   exactly what to install), creates the skill's own environment with the tested versions, then checks itself
   (`python3 scripts/setup.py doctor`: a 1-second smoke test, whether cremi is signed in and how many credits are
   left). The first run downloads about 1 GB, 3–6 minutes; the first lyric alignment downloads a 1.2 GB model (once,
   no account needed). The skill finds `cremi` wherever it is installed.
3. **Clear about where the song comes from.** Cremi does not make music; the song is yours, from your Suno account.
   At brief time Claude asks for everything at once: the music file (on suno.com: open the song → "..." → Download →
   Audio), the lyrics, the character images, and a timed lyrics file *only if you already have one*. Suno on the web
   has no button to download timed lyrics (only unofficial third-party tools), so you do not need to look for one: the
   skill times the lyrics itself.
4. **Lyrics show up when they are sung, and the lines to re-check are named.** Before: text appeared on average
   0.4 s early/late, one line was 1.4 s off, and the table warned about none of them. Now Whisper only finds where each
   line is, and the start is set on the sung syllable (forced alignment). Measured on 2 songs (17 lines, onsets read
   from the vocal spectrogram): mean offset 0.42 s → 0.15 s and 0.73 s → 0.12 s; worst line 1.40 s → 0.50 s. Lines the
   machine is unsure of (e.g. the singer repeats "I'm here" 3 times where the lyrics say 2) are flagged `<-- check`
   with the reason, and Claude points you to those lines. Vocal separation (Demucs) no longer runs on the whole song by
   default (in the test: 100 seconds and no more accurate); if installed, it only gives a second opinion on the
   flagged lines.
5. **Editing.** The "dissolve" effect is gone (it made grainy speckles on faces, like a broken file), replaced by a
   real fade, including in older projects that still say "dissolve". `preview 14` no longer fails on a video with
   fewer than 14 shots. The new `auto_edl.py` builds the first cut from the timed lyrics: cuts on line starts,
   sections, a shot rotation that fits each section, name/title cards in the instrumental parts (a song that starts
   on the voice gets a small name/title tag in the corner instead, with bigger, clearer text than before), and one
   Short from the longest chorus, 15–31 s. You can still edit everything by hand afterwards.

Checked against the earlier test run: the same MV re-edited from the clips already made (0 credits): the 16:9, the 9:16
and the Short all render, transitions are clean, `preview 14` runs.

**Updating to v2.1:** install the new `.skill` file over the old one as before, then ask Claude once to "run the
lyric-music-video setup". Older projects still open.

### v2.0

1. **Lyric alignment** (replaced in v2.1 by the method above). If you drop a Suno timed-lyrics file (`.json`) or an
   `.lrc` / `.srt` into the project folder, the skill uses it to find the lines.
2. **Cuts land on the beat.** When rendering, each cut moves to the nearest beat if it is within 0.15 s. Lyrics never
   move. To switch it off: add `"beat_snap": false` to `project.json`.
3. **A library per idol.** Each finished MV is saved into that idol's folder (default
   `~/Documents/Lyric Video Library/<Idol name>/`, change it with `"library_dir"` in `project.json`): character images,
   approved keyframes (link + local copy), clips, prompts, credits spent, and an index of the idol's MVs. When briefing
   a new MV, Claude lists what already exists so you can reuse good images/clips instead of paying to make them again.
4. **3 ideas before the shot list.** Claude offers 3 clearly different concepts and compares them with the idol's
   earlier MVs so locations, outfits, palettes and shot types do not repeat (repeats are marked ⚠). You pick 1, then
   the shot list is written. For trend inspiration: [treg.to](https://treg.to) can pull data such as trending TikTok
   videos, but it needs your own treg account and charges per call. The skill only mentions it; it never signs up for
   it or calls it.
5. **ChatGPT helps with the creative parts, right inside Claude Code.** If your computer has the Codex CLI signed in
   to ChatGPT, the skill asks ChatGPT to: write the 3 concepts, critique the keyframe sheet before you approve it, and
   suggest lyric fonts/styles. Everyone uses the ChatGPT account signed in on their own machine. ChatGPT only answers
   in text: it makes no images/videos and spends no Cremi credits. Claude still does every Cremi command and all the
   editing. Without Codex, not signed in, or on an error, Claude does it itself as before.

**Optional extras**

| To get | Type once | Without it |
|---|---|---|
| A second opinion on flagged lyric lines (Demucs) | `python3 scripts/setup.py --with demucs` (~300 MB more) | the line is still flagged for you to listen to |
| ChatGPT (item 5) | `brew install codex` (or `npm install -g @openai/codex`), then `codex login` with your ChatGPT account | Claude writes the concepts, critique and font ideas itself |

Check everything: `python3 scripts/setup.py doctor`. Or ask Claude to do it: "run the lyric-music-video setup".
