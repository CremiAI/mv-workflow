# Branch 2 — no music: make the song on Suno with your own account

Suno has **no official public API**. The agent does **not** sign up, does **not** pay, and does **not** use unofficial
APIs or log in on your behalf. You make the song yourself on suno.com (or the app) with your own account / plan, then
put the file in the project. The agent only drafts prompt suggestions and checks the file once you have it.

## Usage rights (re-read Suno's page before you publish)

According to Suno's *Rights & Ownership* page (help.suno.com): songs made on the **free plan** are for non-commercial
use only (Suno keeps the rights); songs made **while you have a paid plan** (Pro / Premier) can be used commercially —
**not retroactively** for songs made while you were on the free plan. An MV for a client / a monetised channel ⇒ the
song must be made on a paid plan.

## The agent drafts suggestions for you to paste into Suno

1. **A tempo that fits the choreography library** (the library is densest around 116–122 and 128–137 BPM — see
   `library.py find --bpm <bpm>`): write `"<bpm> bpm"` straight into the style box, for example
   `"dance pop, 4/4, 124 bpm, punchy four-on-the-floor kick, clear snare on 2 and 4, bright synth bass"`.
2. **A steady 4/4**, no tempo change mid-song, no long half-time stretches ⇒ a clean beat grid, 4×8 blocks cut cleanly.
3. **Sections that are multiples of 8 bars** (marked in the lyrics: `[Intro]`, `[Verse]`, `[Chorus]`, `[Dance Break]`…).
   A `[Dance Break]` without lyrics of 16–32 bars = room for an uninterrupted dance block.
4. Length 1:30–3:00 (each 15 s dance block is one generation — a longer song costs more, see `cost-table.py`).
5. With lyrics ⇒ sing scenes between the dancing (`dance-script.py --sing verse`). Instrumental ⇒ all dance.

## What you do

1. Log in to Suno with your own account → *Create* → paste the style + lyrics (or turn on Instrumental) → make
   2 versions → listen and pick one.
2. Download **WAV** if your plan allows it (MP3 works too) → save it as `mv/<slug>/audio/<song-name>.wav`.
3. Write down the plan you used + the creation date in `mv/<slug>/audio/SOURCE.txt` (proof of commercial rights).

## What the agent does next

`mv-song-analysis` on that file → `song.json` (lock the BPM by ear) → `status.py mv/<slug>` points to the next step.
