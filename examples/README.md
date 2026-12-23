# Examples

Small sample projects for trying the workflow without a song of your own. The first part costs nothing; the optional
second part makes one character sheet and one scene image (about 42 credits) under a cap you set.

## `porch-light/` — 24 seconds, 3 scenes

An original song section written for this repo ("Porch Light": an intro and four sung lines, 96 BPM) and one character
(Mara, mid 60s, waiting on her porch). It holds what the first steps would have written:

| File | Written by (step) | What to look at |
|---|---|---|
| `song.json` | mv-song-analysis (1) | beat grid (a downbeat every 2.5 s), sections, lyric lines with word timings, vocal pauses ([format](../.claude/skills/mv-song-analysis/references/song-json-schema.md)) |
| `assets/assets.json` | mv-character-sheet / mv-design-sheets (3–4) | the character with her identity locks (`age`, `hair`), wardrobe, location and prop — descriptions written, no sheet images yet (`url` empty) |
| `README.md` | — | the short version of this page, for an agent that opens the folder first |
| `storyboard.json` | mv-storyboard (5) + the `image` / `video` parts of steps 6–7 | scenes and every shot cut on a downbeat, `Action:` / `State:` lines, uneven shots, a mission chain, shot text sized for MiniMax H3 (250–550 words per scene) ([format](../.claude/skills/mv-storyboard/references/storyboard-json.md)) |

There is no audio file: `song.json` stands in for the analysis, so the steps that need the sound (analysis, lip-sync,
edit) are not part of this example.

### 1. Free steps (0 credits)

Projects live in `mv/` (git-ignored; a fresh clone does not have it yet). From the repo root:

```bash
mkdir -p mv && cp -R examples/porch-light mv/porch-light
python3 -I .claude/skills/mv-storyboard/scripts/check-storyboard.py mv/porch-light/storyboard.json
python3 -I .claude/skills/mv-image-prompt/scripts/build-image-prompts.py mv/porch-light/storyboard.json --all
python3 -I .claude/skills/mv-character-sheet/scripts/build_sheet_prompt.py mv/porch-light --only Mara
```

- The storyboard check writes `storyboard-check.md` (0 errors).
- The image builder writes `prompts/image/S0*.txt` but **holds** every scene: Mara has no character sheet yet, and a
  scene image without it invents her face (a different face in every scene). It prints what to make first and the
  price.
- The sheet builder writes `assets/characters/mara/prompt.txt` and `assets/sheet-commands.sh` and prints the price
  (~29 credits with gpt-image-2 2K).

### 2. One sheet and one scene image (~42 credits, optional)

Needs `cremi login`. Set the project's cap first; the money gate refuses to spend without one:

```bash
python3 -I .claude/skills/mv-make/scripts/project.py cap mv/porch-light 50 --note "example: 1 sheet + 1 scene image"
cd mv/porch-light && sh assets/sheet-commands.sh && cd ../..
python3 -I .claude/skills/mv-image-prompt/scripts/build-image-prompts.py mv/porch-light/storyboard.json --scene S01 --model nano-banana-2
```

- The sheet line goes through the money gate (`cremi-spend.py`), prints the CLI's progress as it comes, logs the
  charge in `spend-log.jsonl` and writes the sheet's url into `assets/assets.json` (`status: rendered`). Look at
  `assets/characters/mara/sheet.png` before going on.
- Now the image builder prints a runnable command for S01 that sends the sheet as Image 1 (~13 credits with
  nano-banana-2 2K). Run it from `mv/porch-light`, as printed.

### 3. Quote the clips (0 credits)

```bash
python3 -I .claude/skills/mv-video-prompt/scripts/build-video-prompts.py mv/porch-light/storyboard.json --all --quote
```

MiniMax H3 (the board's video model) needs an image: once the sheet exists, it is sent with each clip. `--quote`
asks Cremi for the price of each clip; nothing is submitted. Submitting is a separate, paid step
(`mv-render-cremi`). Before the sheet exists, `--model seedance-2.5` builds and quotes text-only prompts instead.

### Or ask the agent

From Claude Code opened at the repo root:

```text
Copy examples/porch-light to mv/porch-light, check its storyboard and build the image and video prompts.
Quote only, generate nothing.
```
