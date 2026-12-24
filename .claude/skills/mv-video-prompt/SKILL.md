---
name: mv-video-prompt
description: Use only when working in the cremi-mv-workflow repo (Cremi MV workflow, projects in mv/<slug>/). Writes the scene narration for each AI music-video clip, then assembles the FINAL video prompt per model (MiniMax H3, Seedance 2.0, Seedance 2.5) — adding the Style, References, identity lock, Format and model tail that the cremi CLI does not add — counts characters against the cap, prints the `cremi video` command and runs `--quote`. Includes lip-sync and clip chaining. Use when the user says "video prompt", "clip prompt", "write shots for H3", "Seedance prompt", "assemble the prompt", "Ref2VA", "lip-sync prompt", "chain clips". Runs after mv-storyboard and mv-image-prompt, before mv-render-cremi.
---

# mv-video-prompt — clip prompts per model

> **Repo check first.** This skill works only in a clone of
> [cremi-mv-workflow](https://github.com/CremiAI/mv-workflow), with commands run from the repo root: it calls
> the repo's scripts by path, and its paid steps rely on the repo's credit cap and money hook. If
> `.claude/skills/mv-make/scripts/cremi-spend.py` is not under the current folder: when the repo was just cloned, `cd`
> into it; otherwise stop and tell the user to clone the repo and open Claude Code or Codex in it (README → Install). Never run
> this skill's commands from a copy installed anywhere else.

**The CLI sends exactly the text you write and assembles nothing.** Style, References, identity lock, the duplicate
guard, Avoid and the model tail have to be in the text: this skill adds them with a script. **A clip follows the image, not the text** (STD-35, MQ1-03; R1 §4c: text in a clip prompt has under 3 % effect):
the look and the identity must already be in the images from step 6; the text here handles motion, order and state.

## Example

```text
Write the clip prompts for Seedance 2.5 and quote them. Generate nothing.
```

On the bundled example (copy `examples/porch-light` to
`mv/porch-light` first), 0 credits:

```bash
python3 -I .claude/skills/mv-video-prompt/scripts/build-video-prompts.py mv/porch-light/storyboard.json --all --model seedance-2.5 --quote
```

Writes `prompts/video/S01.seedance-2.5.txt` and so on, plus one line per clip in `prompts/video/jobs.jsonl`.

## In / out (`mv/<slug>/`)

| File | Role |
|---|---|
| `storyboard.json` | scenes, `shots` (times), `State:`, refs; **writes** `scenes[].video` (schema: `mv-storyboard/references/storyboard-json.md`) |
| `assets/assets.json` | sheet urls; `age`, `hair` for the identity lock |
| `scenes[].image.url` | scene image / first frame from mv-image-prompt |
| **writes** `prompts/video/S01.<model>.txt` | final prompt, sent verbatim |
| **writes** `prompts/video/jobs.jsonl` | command, duration, chars/cap, credit estimate + quote → read by mv-render-cremi |

## Process

1. Pick the model: the board's lane (`video_model`). Read EXACTLY ONE model file: [minimax-h3.md](references/minimax-h3.md) · [seedance-2.0.md](references/seedance-2.0.md) · [seedance-2.5.md](references/seedance-2.5.md).
2. Write the `video` block for each scene following [writing-shots.md](references/writing-shots.md): `scene`, `cast_and_set`, `first_frame`, one `shots[i].text` (+ `sound`) per storyboard shot, `physics`, `light`. Call every person/object by `@Name`, exactly the registered name; a person who is present but never called `@Name` in the text loses their sheet and comes out as a stranger (MQ1-04). Do not write timestamps, style, aspect ratio, resolution or quality phrases — the script adds them.
3. Singing scenes: add what [lipsync.md](references/lipsync.md) says; cut the song slices (WAV, as long as the clip, **opening exactly at the vocal entry**):
   `python3 -I .claude/skills/mv-video-prompt/scripts/cut-audio-slices.py mv/<slug>` → `clips/audio/<id>.wav` + `slices.json`.
   - **Slice-edge rule (R5 section 7, NG5-01):** H3 opens the mouth 0.4–0.9 s before the vocals whenever the
     vocals enter after a silence at the start of the slice. A singing scene with >= 0.15 s without vocals at the start
     ⇒ the slice opens 50 ms before the vocal entry (`vocal_activity` in song.json; without a stem, the first word of
     `lyric_lines`). The SCENE edge stays put (the cut is on the beat); the pre-vocal gap is a non-singing shot that
     takes the clip's first frame, held still in the edit (`slice` in the EDL). When you assemble in step 4 with
     `--audio`, the script shifts the shot marks, downbeats and duration to the slice edge — the cut points inside the
     clip keep their exact second in the song.
   - Default only for `minimax-h3*` boards (measured on H3; the H3 API under the same condition: −30 ms, no harm).
     Seedance not measured ⇒ scene edge; `--edge vocal` to try it. Warnings: frame hold > 0.75 s (move the scene edge in
     the storyboard) · a silence >= 0.5 s inside the slice, then vocals again (the mouth may open early there again —
     R5 T2 seed B; measure-lipsync-offset measures it).
   - Not fixable with: timestamps in the prompt, trimming the lead-in, a 20-step graph; `<d>` or mp3 are not the cause.
   Chained scenes: [clip-chaining.md](references/clip-chaining.md).
4. Assemble + count + quote ($0):
   ```bash
   python3 -I .claude/skills/mv-video-prompt/scripts/build-video-prompts.py mv/<slug>/storyboard.json --all --model minimax-h3 --quote
   python3 -I …/build-video-prompts.py mv/<slug>/storyboard.json --scene S03 --model seedance-2.0 --mode first-frame --quote
   ```
   ERROR (no command written): unknown `@name` · a character never called by name · over the character cap · the model requires an image and there is none · first frame on a model that treats the image as a reference · scene longer than the model's cap. HINT: word count outside the range, a ref dropped by the slot cap, an asset given only as text.
   `--quote` only runs when every image/audio is a public URL (local files would be uploaded). The URL must be the final URL, no redirect.
   Compare another option (another model, no audio): `--quote-only` — writes no prompt/job. Writing a job without
   `--audio` over a job with audio for the same scene + model is blocked (the last line wins in mv-render-cremi),
   unless `--force`.
5. Read one prompt per model with your own eyes (line order, `<Subject N>` / `@Image N (Name)` labels, no repeated lines).
6. Add up the credits (quote) against the cap → hand `jobs.jsonl` to `mv-render-cremi`.

## What the script assembles

| Seedance 2.0 / 2.5 | MiniMax H3 (Ref2VA) |
|---|---|
| `Style:` · `References:` (role of each image) · identity lock · `Format:` (cut times, **no** "Downbeats at", MS-10) · Scene / Cast and set / First frame · `0-1.672s:` shot · Physics · Light · (singing) · closed mouths when not singing · Opening/Closing state (2.0) · model tail · motion line · duplicate guard · no-subtitles line | **design sheets only** (`reference_video`): `subject_definitions` (`<Subject N>` from `<Picture N>`, lock, duplicate guard) · `summary` (`[reference generation]`, Format + downbeats, mouths, no text) · `retention_analysis` · `detailed_description` (`[Shot 1]`, `[Shot 2] At 00:03.344, the shot cuts to …`, lyrics in `<d>`) · `overall_soundscape`. **With a scene image** (`reference_preview`): the format on the left with `Image N` labels, the scene image is Image 1, a `Song reference:` line, lyrics on the "Sung lyrics…" line, no `<d>` (minimax-h3.md) |

Dropped on purpose: "4K HD, rich details" (R1 T5, R4 Q6) · the negative phrase "reference-sheet layouts, turnaround…, plain studio backdrops" (MS-07) · BytePlus's long anti-twin sentence → one short positive line (NG4-06, NG4-11) · "Downbeats at" on Seedance (MS-10). Keep the identity lock short: the reference image holds the face, not a block of text (NG4-06).

## Models and text caps ([video-models.json](references/video-models.json))

Live prices and model list: `cremi models --type video`, the real
price with `--quote` — no price table is copied into the repo. The script estimates prices from the live table at run time.
The profiles below are what the skill relies on to write prompts; if they drift from Cremi, `python3 scripts/check-model-table.py` reports it.

| Model | Text cap | Images | First/last frame |
|---|---|---|---|
| `minimax-h3` | **7,000 characters, hard** (SP-13) | ≤5, `image_url` required, used as a REFERENCE | no |
| `minimax-h3-max` | 7,000 | ≤2 | no |
| `seedance-2.0` | no known hard cap; 10,810 ran fine (PD-39) | ≤9 refs **or** a first frame | yes, `--end-image` |
| `minimax-h3-lite` · `-highspeed` | 7,000 | ≤5, image optional, used as a reference | no (not A/B tested) |
| `seedance-2.0-mini` | as 2.0 | ≤9 refs **or** a first frame | no (not A/B tested) |
| `seedance-2.5` | not measured | ≤9, used as references | no |
| `seedance-2.5-flash` | not measured | ≤9, used as references | no (not A/B tested) |

Other models (Kling, Wan, Veo, PixVerse, Grok, Omni) have no prompt-writing guide in the skill yet.

Dry run 2026-11-25 (S01–S03, 7+5+9 s, 720p): **H3 39+28+50 = 117 cr**, **Seedance 2.0 167+119+214 = 500 cr** (quote). Price is roughly linear in seconds. No model wins on both axes: Seedance 2.0 has the smoothest motion, H3 is the cheapest and the ugliest, PixVerse V6 has the best frames but choppy motion (AB-29). Whether Seedance 2.5 beats 2.0: nobody has measured it (MQ2-07). The CLI takes no seed; the seed is not the secret — to keep a good take, keep the FILE (STD-55, AB-26).

## Getting the words right

| Say | Term | Meaning |
|---|---|---|
| reference image | r2v / reference | an image for the look; on Seedance 2.0 it excludes a first frame |
| image as first frame | i2v / first frame | the clip opens on exactly that image |
| H3 prompt format | Ref2VA | `<Subject N>`, `<Picture N>`, `<Audio N>`, `[Shot N] At MM:SS.mmm` |
| shot mark | shot marker | Seedance `2.8-6.9s:` · H3 `[Shot 2] At 00:02.784,` — using the wrong one shifts cuts by up to 1 s (NG4-03) |
| truncated prompt | prompt cap | H3 7,000 characters; text over the cap is lost from the end (NG4-08) |
| line that keeps the right person | identity lock | "@Image 1 is Walt, apparent age…, hair…" |
| line against duplicates | duplicate guard | placed last; off when `double` is intended (MA-20) |
| model tail | model tail | the model's own quality/stability line |
| quote | `--quote` | prints the price, charges nothing |

## Review

Do not stop at the writing step. At the end of the step, show the user: the `jobs.jsonl` table (scene · model · seconds · chars/cap · quoted credits · running total) + one sample prompt per model. The user approves the **credit cap** (D2, asked once per session) before moving to mv-render-cremi. Switching models for a hard scene (dance, crowds, a continuous chain) is the user's decision, with the quote for both options.

## Assumptions in force

- D1: every clip renders through the cremi CLI; the prompts assembled here are what the CLI sends, as is.
- D2: no cap yet; always `--quote` first, add up, ask for the cap once.
- D4: write by the agreed rules (MS-01, MS-04, MS-06, MS-10, MS-14, MA-15, MA-21), not by whatever code is running.
- The word range (`director_words`) is a hint; on H3 only the **character** cap is hard (MS-01; NG4-09: a short prompt does not lose for being short).

## Still missing

- No guide for Kling, Veo, Wan, PixVerse, Grok even though the CLI has those models (the script has no profile).
- Seedance 2.5 vs 2.0 not measured (MQ2-07); the 2.5 text cap not measured.
- H3 with reference audio runs through MiniMax's own API and costs more: check `--quote` per scene.
- The H3 word range (280–500) is an estimate, not yet replayed on sent prompts as MS-01 requires.
- Dedicated lip-sync (OmniHuman, sync.so) is not in the CLI; MV #1 had no lip-sync, so `lipsync.md` is still a provisional section.
