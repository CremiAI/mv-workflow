# Package `sketch-to-video` (optional)

Vertical "STORYBOARD ↔ FINAL" reel: the pencil storyboard sheet on top, the AI final below, fast cuts exactly on the
beat, both halves change picture on the same frame. Agent workflow: [SKILL.md](SKILL.md). Package version: `VERSION`.

## Enable / disable (macOS, Windows, Linux — run from the repo root)

```bash
python3 -I scripts/packages.py enable sketch-to-video    # link packages/sketch-to-video → .claude/skills/sketch-to-video (gitignored)
python3 -I scripts/packages.py list                      # status of the packages
python3 -I scripts/packages.py disable sketch-to-video   # disable (packages/ stays as it is)
```

Once enabled, open a **new** Claude Code session in the repo and say "make a sketch to video reel from this song:
<file>". Until you enable it, no skill changes for anyone else. Codex: read `packages/sketch-to-video/SKILL.md` directly.

## 0-credit test run (fake data)

```bash
S=packages/sketch-to-video/scripts; P=mv/test-reel
python3 -I $S/make-test-data.py     $P           # click 100 BPM + song.json + sample shot list + 9 testsrc clips
python3 -I $S/plan-cuts.py          $P           # 12 shots on the beat → edit/edl.json + edl-storyboard.json
python3 -I $S/frame-storyboard.py   $P --draft   # numbered blank template sheets
python3 -I $S/build-reel-prompts.py $P           # sheet prompts + video jobs (only writes files)
python3 -I $S/split-screen.py       $P           # edit/reel.mp4 1080×1920
python3 -I $S/qa-reel.py            $P           # cut-on-beat QA + sync of both halves (exit 0 = PASS)
```

Measured on 2026-11-29 on fake data: 11 cuts, max beat offset 16.7 ms (frame rounding at 24 fps), both halves change
picture on the same frame (11/11 pairs, 0 ms offset).

## ffmpeg without `drawtext` (Homebrew on macOS, macOS CI runners)

The STORYBOARD / FINAL labels, the text on the template sheet and the `#N` shot number need text drawn on the picture.
`packages/_shared/text_overlay.py` checks `ffmpeg -filters` and picks a mode, no configuration needed:

| Mode | When | What the text looks like |
|---|---|---|
| `drawtext` | ffmpeg has the filter (built with libfreetype) | as before, accents kept |
| `pillow` | no drawtext, the Python running the script has Pillow (e.g. `.venv/bin/python -I …`) | PNG label image + `overlay`, accents kept |
| `pixel` | neither (e.g. the system `python3 -I`) | built-in 5×7 pixel font, UPPER CASE without accents, + `overlay` |

Any mode other than `drawtext` ⇒ prints `⚠ label WARNING: …` to stderr once. A label image that fails to render ⇒
that label is dropped with a warning, the video still comes out. Force a mode to test (or to drop the labels
entirely): `CREMI_LABEL_MODE=drawtext|pillow|pixel|none`. Does your ffmpeg have drawtext:
`ffmpeg -hide_banner -filters | grep drawtext`.

## Shared modules (`packages/_shared/`, also used by `dance-to-video`)

| Module | What it does |
|---|---|
| `beat_grid.py` | reads the `song.json` beat grid; places N-beat shots from a downbeat (`cuts_on_beats`); splits blocks on downbeats clamped to a cap in seconds (`split_blocks`, the 4×8 blocks of dance-to-video) |
| `beat_cut_qa.py` | measures cut ↔ beat offsets, scores PASS/FAIL; detects cuts in one panel of a video; checks two panels are in sync |
| `comparison_layout.py` | layout of N stacked, labelled panels + the ffmpeg compose command (2 panels here, 3 panels RESULT/DEPTH/PREVIS for dance-to-video) |
| `text_overlay.py` (+ `pixel_font.py`) | draws text on video: drawtext if ffmpeg has it, else a label image (Pillow / pixel font) + overlay |

Reused, not rewritten: `mv-song-analysis` (BPM, downbeats), `mv-edit/assemble-mv.py assemble` (frame-accurate
assembly for both halves), `mv-render-cremi/cremi-submit.py` (quote, submit, download clips), `mv-make/cremi-spend.py`
(money gate for images), `scripts/_live_prices.py` (live image prices), `scripts/_workflow_source.py` (branch / version
source).

## Open question: which video model to use (not measured yet)

Nobody has compared the two lanes yet: with the same 9-setup shot list (12 shots, ~14 s), which one keeps the character
consistent and gives more usable inserts? Until someone measures it, either lane works. Running the comparison
yourself costs about 900 credits at 2026-11-29 prices:

| Branch | Item | Quote 2026-11-29 (`--quote` / live prices, 0 credits) |
|---|---|---|
| shared | 9 storyboard sheets gpt-image-2 1K | 9 × 13 = 117 |
| shared | 9 reference frames gpt-image-2 1K (nano-banana-2: 9 × 8 = 72) | 117 |
| A | 9 clips minimax-h3 720p (7 × 4 s + 2 × 6 s) | **220** |
| B | 9 clips seedance-2.0 480p (7 × 4 s + 2 × 6 s) | **460** |
| | **A/B total** | **914** |
| optional | 1 seedance-2.0 480p 14 s run, 9 images + 14 s of music (count the cuts the model makes itself) | +160 |

Measure: `qa-reel.py` on both branches (cutting on the beat belongs to the edit, so both must PASS equally); face /
clothes / hands through mv-clip-qa; a person blind-compares the two `edit/reel.mp4` (mv-clip-qa `blind-compare.py`).
Prices follow Cremi: quote again right before running (`cremi-submit.py quote`).
