---
name: mv-short-studio
description: Use only when working in the cremi-mv-workflow repo (Cremi MV workflow, projects in mv/<slug>/). Shortcut path for a vertical 9:16 SHORT VIDEO (1–3 clips, each ≤15 s) with the STUDIO preset — one character sitting and lip-syncing in a recording studio: character image + studio image → cut the song section into slices ≤15 s → one lip-sync clip per slice, several models to compare → a quote table (0 credits) → generate in tiers within the cap → assemble over the original song. At most 3 questions from idea to quote table. Use when the user says "studio singing short", "short lip-sync video", "quick vertical singing clip", "character singing in a studio", "make a lip-sync short", "singing clip for the channel", "quote a short video". Not for a long multi-scene MV (that is mv-make).
---

# mv-short-studio — studio short video, ≤3 questions to the quote

> **Repo check first.** This skill works only in a clone of
> [cremi-mv-workflow](https://github.com/CremiAI/mv-workflow), with commands run from the repo root: it calls
> the repo's scripts by path, and its paid steps rely on the repo's credit cap and money hook. If
> `.claude/skills/mv-make/scripts/cremi-spend.py` is not under the current folder: when the repo was just cloned, `cd`
> into it; otherwise stop and tell the user to clone the repo and open Claude Code or Codex in it (README → Install). Never run
> this skill's commands from a copy installed anywhere else.

A thin orchestration layer over the existing skills: project folder + cap (`mv-make/scripts/project.py`), lip-sync
prompt rules (`mv-video-prompt/references/lipsync.md`, `build-video-prompts.py`), submit + spend log
(`mv-render-cremi/scripts/cremi-submit.py`). No song analysis needed (torch, whisper) — only `python3`, `ffmpeg` and a
logged-in `cremi`. Machine check for this path only: `python3 scripts/doctor.py --minimal` (`.venv` becomes optional);
if anything is missing, follow the `mv-setup` skill with `--minimal`.

Command: `python3 -I .claude/skills/mv-short-studio/scripts/studio.py <command> mv/<slug> …` from the repo root.

## Example

```text
Make a studio short from this song: ~/Music/my-song.mp3. Section 0:54–1:24. Character: a woman in her twenties,
shoulder-length hair, denim jacket. Quote first, generate nothing yet.
```

Creates the project, cuts the 30 s section into slices of 15 s or less, and shows `quote.md`: the price per model, 0
credits spent. The user then sets a cap and picks a model.

## Asking — at most 3 times before the quote table

If the user already said everything in the first message, do not ask again. Whatever is missing goes into **one** question:

1. **The brief** (one round): the song file (drag it into the chat) · which section, start–end seconds (default: the
   first 30 s with vocals; put the start edge exactly where a sung line begins — the model opens the mouth early if the
   slice opens inside a silence, NG5-01) · what the character looks like (age, hair, clothes — Claude rewrites it as an
   English description) · anything special about the studio.
2. *(only when the project has no cap yet — before the first paid step, NOT needed for the quote)* the credit cap for
   the whole project; suggest one from the quote table you just produced. Record it: `project.py cap mv/<slug> <credit>
   --note "<who approved, when>"`.
3. After the quote table: **which model to generate** (default: tiers — 1 slice on the cheapest model first).

## Steps

| # | Command | Output | Money |
|---|---|---|---|
| 1 | `create mv/<slug> --song <audio> --from <s> --to <s> --name <Name> --character "<EN>" [--room "<EN>"] [--models a,b,c]` | `project.json`, `studio.json`, `clips/audio/L01.wav…` (WAV 48 kHz, ≤15 s, adding up exactly to the selected section — 0 samples off), `prompts/image/*.txt`, `storyboard.json`, `assets/assets.json` | $0 |
| 2 | `upload mv/<slug>` | URLs for the song slices (and the images if they exist) — `prompts/upload-cache.json` | free |
| 3 | `quote mv/<slug>` | `prompts/video/jobs.jsonl` (each slice × each model, id `L01.<model>`, lane cremi) + **`quote.md`**: credits, cr/s, total per model + 2 images, converted to $ at the customer credit price | 0 credits (`--quote`) |
| ★ | Show the quote table to the user. No cap yet ⇒ ask question 2 | | |
| 4 | `images mv/<slug>` | `frames/character.png` (gpt-image-2 2K, 3:4) → `frames/studio.png` (nano-banana-pro 2K 9:16, `--reference` the character image) through `cremi-spend.py` | live price, printed in `quote.md` |
| ★ | The user looks at the 2 images. Wrong face/clothes ⇒ fix the description, move the bad image out of `frames/` (into `frames/old/`), run `images` again | | |
| 5 | `quote mv/<slug>` again | the jobs now carry the studio image as the scene reference (H3 uses the scene-image format) | 0 |
| 6 | `submit mv/<slug> --model <cheapest> --only L01` → check → `--yes` | `clips/L01.<model>.mp4`, `manifest.jsonl`, `spend-log.jsonl` | per the quote |
| ★ | Watch the first slice's clip. Good ⇒ submit the rest (`submit … --model M --yes`), compare other models if the cap allows | | |
| 7 | `assemble mv/<slug> --model <M>` | `edit/<M>.mp4` 1080×1920, over the original song section, exactly as long as the selected section (≤1 frame off, the script checks) | $0 |

`submit` without `--yes` only runs the quote of `cremi-submit.py`. No cap / over the cap ⇒ `cremi-spend.py` and
`cremi-submit.py` exit 3 / 4 **before** any paid `cremi` command. Never type `cremi image|video` directly (the hook blocks it).

## Default models (tiers cheap → best, all take `--audio`)

`minimax-h3-lite` · `minimax-h3-highspeed` · `seedance-2.5-flash` — all three are in `video-models.json` and in the live
table (`python3 scripts/check-model-table.py`). Change them with `--models`. Prices always come from `--quote` (step 3),
never estimated from the table: measured 2026-11-28, plain `minimax-h3` **with `--audio` costs almost twice** as much as
without audio, while the three default models do not change.

## Known limits

- The first slice opens exactly at `--from`; the skill does not detect the vocal entry (that needs `mv-song-analysis`). Pick `--from` at the start of a sung line.
- No per-clip lip-sync offset measurement like `mv-edit` step 2b (`measure-lipsync-offset.py`) — the assembly hard-cuts on the slices.
- Seedance lip-sync from `--audio` is not measured on this path; H3 is measured (lipsync.md).
- One character, one room, one framing (medium close-up). Storytelling / many scenes ⇒ `mv-make`.
- Against a reference version (Promptwise, Hedra): blind comparison with `mv-clip-qa/scripts/blind-compare.py`; it only records the votes, it sets no threshold.
