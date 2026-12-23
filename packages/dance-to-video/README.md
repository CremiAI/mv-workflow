# `dance-to-video` package (optional) — dance MVs from real choreography

The moves come from **real dancers** (video → depth/pose, anonymized); the AI only swaps the dancer for your character
and builds the location and the camera. All 3 phases are in: P1 (blocks ①②, use case 3) + P2 (blocks ③④, use cases
1/2/4, cost table) + P3 (block ⑤ generation through the money gate — DRY RUN by default, ⑥ QA, block joining + post,
redrawn / group character sheets, A/B plan). The AI is never left to invent the choreography (measured: that gives
~0.5 s of real dancing per 43 s). The package runs through Claude + the skills in this repo; it is **not** part of
Cremi Studio. Agent workflow: [SKILL.md](SKILL.md). Package version: `VERSION`.

## Enable / disable (Mac, Windows, Linux — repo root)

```bash
python3 -I scripts/packages.py enable dance-to-video     # links packages/dance-to-video → .claude/skills/dance-to-video (gitignored)
python3 -I packages/dance-to-video/scripts/setup-env.py install   # own venv + models (~1.4 GB, only needed for depth/pose)
python3 -I scripts/packages.py disable dance-to-video    # disable (packages/ stays; venv/models in .packages-venv, .packages-cache — delete by hand if you want)
```

Until you enable it, the skill list does not change (re-measured for this package: CHANGELOG 0.8.0). Codex: read
`SKILL.md` directly.

## Rules

- **Music** is your input. Never take the music from a dance video. Depth/pose are **always silent**. Pick the
  choreography **for the new music**, then build the MV.
- **Choreography sources** must be free of copyright problems: free-license stock (Mixkit Free, Pexels, Pixabay —
  record each video's license), Wikimedia Commons CC0 / CC BY / public domain (record the credit), or self-filmed.
  **Banned**: TikTok, Instagram, creators' YouTube (the schema blocks page links, file links and credits that point
  there). The license of the *video* does not cover the rights to the *dance*: from Commons, only folk / traditional
  dance is accepted (`source.choreo = folk`).
- Downloading an original video: **approve each time, per id** (one-time code, valid 15 minutes). There is no batch
  download command.
- Once depth (+pose) exist: **delete the original video**; keep only depth/pose + source metadata (link, license,
  author, retrieval date, sha256 + segment [t0, t1] of the original, so the exact file can be downloaded again).
- Money: P1, P2 = 0 credits (P2 only uses `--quote`). Generation (P3) is a dry run by default; a real submit goes
  through the shared money gate (`cremi-submit.py`, project cap) like every `mv-*` skill; character sheets through
  `cremi-spend.py`.

## 4 use cases — the skill asks "what do you have?", anything missing takes an extra branch

| # | You have | Missing | Extra branch → then continue as (1) | Phase |
|---|---|---|---|---|
| 1 | music + choreography + character | — | analyse the music → choreography to depth → redraw the character sheet with the template (adjust wardrobe, makeup — `suggest-character.py --from <key>`) → script + previs → compose 1 ref video per block → generate → QA → join | **P3 ✅** (generation: dry run by default) |
| 2 | choreography, character | music | make the music on **Suno**: there is no official public API ⇒ you make it with your own Suno account / plan and put the file in `mv/<slug>/audio/` ([references/suno-music.md](references/suno-music.md)). Commercial rights depend on the plan (free plan: non-commercial; Pro/Premier: commercial, not retroactive). The agent does **not** sign up, does **not** pay, and does not use unofficial APIs | **P2 ✅** (guide) |
| 3 | music, character | choreography | pick ready-made depth from the library: match BPM (also ½ / ×2), energy, length, number of dancers; **join several segments** on eight-count boundaries, speed change ≤ ±4 % — `pick-choreo.py` | **P1 ✅** |
| 4 | music, choreography | character | suggest characters that fit the music (BPM) + dance style → character sheet with the dance template (character + adjustable wardrobe / makeup look) → mv-character-sheet prompt + live price — `suggest-character.py`; group dance ⇒ ONE group sheet (members N, different faces) | **P3 ✅** (no drawing) |

## The workflow's 6 blocks

```
your music ── mv-song-analysis (song.json: BPM, downbeat) ─────────────────────┐
choreography: library ① / self-filmed ── ② depth + pose (silent, anonymized) ──┼─ ③ script + previs (4×8 blocks, cuts on bar lines)
character: character sheet from the template ──────────────────────────────────┘        │
                                     ④ compose 1 ref video per block (depth ‖ previs) ←─┘
                                     ⑤ generate with Seedance 2.5 via cremi (ref video + character image + music) ─ ⑥ QA ─ mv-edit
```

| Block | What it does | Output | Phase |
|---|---|---|---|
| ① Choreography library | metadata + license per entry, filter by BPM/energy/dancers/length, approved download, segment joining | `library/library.jsonl`, `pick-choreo.py` | **P1 ✅** |
| ② Depth / pose | Video Depth Anything Small (MPS/CUDA/CPU) + MediaPipe Pose; same fps + frame count + length as the original; anonymization gate; tempo from motion | `<id>.depth.mp4`, `.pose.mp4`, `.pose.points.json` | **P1 ✅** |
| ③ Previs script | sing / dance sections on eight-count boundaries, 4×8 blocks (≤ 15 s, split evenly), choreography placed by beat index, shot plan (shot size, camera, cuts on bar lines, long take); headless Three.js clay-render previs with music + beat grid | `dance/blocks.json`, `dance/shot-plan.md` ★, `dance/previs/block-NN.previs.mp4` — `dance-script.py`, `previs.py` | **P2 ✅** |
| ④ Compose ref | 1 ref video per block (the Seedance API caps each reference type at 15 s) — 2 layouts to A/B: depth ‖ previs, or the pose stick figure standing in the previs scene; + music slice | `dance/ref/block-NN.{side-by-side,overlay}.mp4`, `.music.wav` — `compose-ref.py` | **P2 ✅** |
| ⑤ Generate + character | prompt per layout (moves from the left panel / stick figure, camera from the previs, character from the sheet, always bouncing on the beat); DRY RUN by default (commands + `--quote` + total cost table + money gate); `--submit --yes` ⇒ `cremi-submit.py` (project cap) | `dance/jobs.jsonl`, `dance/dry-run.md`, `clips/` — `generate-blocks.py` | **P3 ✅** |
| ⑥ QA | move match per eight-count (clip joint angles ↔ the original choreography's `points.json`), taste flags (ends arms raised + static camera, few moves / standing still), shot size + cuts vs the shot plan, cuts on the beat (`beat_cut_qa`), blind copies for human eyes; pick the ★ take | `dance/qa/dance.md`, `picks.json` — `dance-qa.py` | **P3 ✅** |

### Additions that round out the workflow

| Addition | Why | Phase |
|---|---|---|
| Character sheet from the template, adjustable wardrobe / makeup | the character stays consistent across every block; use case 1 (`--from`, keeps identity) + 4 | **P3 ✅** prompt + price (drawing: mv-character-sheet) |
| Group dance | ONE group sheet (members N, different faces) — `redraw` / `entry` build `type: group`; generation prefers the group sheet when the choreography has ≥ 2 dancers | **P3 ✅** |
| Sing ↔ dance transitions | ~80 % of dance MVs have vocals (RS1-02): sing shots (lip-sync, H3) are separate from dance shots (Seedance + choreography); switch on eight-count boundaries — `dance-script.py --sing` | **P2 ✅** |
| Cost table before generating | blocks × model × resolution × takes, quoted with `--quote` at 0 credits — `cost-table.py` (measured 2026-11-30: 252 cr per 15 s block, 202 per 12 s block, Seedance 2.5 480p with ref) | **P2 ✅** |
| Sync a self-filmed video with the song | audio onset correlation (±10 s, coarse 25 Hz → fine 200 Hz), then shift the silent video — `sync.py` | **P2 ✅** |
| Listen-and-count to lock the BPM | BPM estimated from motion is weak (P1) ⇒ a preview with clicks + a 1–8 count, tap-tempo regression — `listen-count.py` | **P2 ✅** |
| Automatic scoring | joint-angle correlation per eight-count, clip ↔ choreography; `points.json` is already saved in P1 — `dance-qa.py` | **P3 ✅** |
| Join blocks + post | dance blocks interleaved with sing blocks on eight-count boundaries → mv-edit's `edit/edl.json`; upscaling: options listed only | **P3 ✅** `join-blocks.py` |

## Library — where it lives, and why

| What | Where | Git | Why |
|---|---|---|---|
| metadata (`library.jsonl`) + depth previews (`previews/<id>.jpg`, ~10 KB) | `packages/dance-to-video/library/` | **yes** | small; everyone picks from the same catalogue; no faces (depth) |
| depth / pose videos, joint points | `mv/_dance-library/` | no (`mv/` is gitignored; a test keeps videos out of the git folder) | heavy (~3–8 MB per entry); survives branch switches like MV projects |
| temporary original videos, download approval codes | `mv/_dance-library/originals/`, `.pending-approvals.json` | no | the original is deleted as soon as depth + pose pass |

The depth/pose videos are not in git and are not published (Mixkit's license forbids redistributing items as a stock
collection); for the same reason the public release has no preview image for Mixkit entries, only the link to the
Mixkit page (`source.url`). On a new machine, rebuild only the entries you need, one approved download at a time:
`library.py download <id>` → `ingest-library.py <id>`.

**Current contents (2026-11-30): 31 segments**, 15–30 s, 704 s in total — 24 Mixkit Free + 7 Commons folk dances
(CC0 / PD / CC BY). club 7 · party 7 · folk 7 · freestyle 6 · hiphop/street 5 · contemporary 4 · choreo 3 ·
breakdance 1; solo 13 · 2–3 dancers 8 · 4+ dancers 10; estimated BPM 86–160. Browse with `library.py find`; 8 entries
have `note: weak reference …`. Pexels / Pixabay block automated access (403, needs your own API key) ⇒ none yet.

JSONL (not YAML): the standard library reads it, one entry per line ⇒ clean diffs. Field schema:
[references/library-schema.md](references/library-schema.md). Test / demo library: `--library DIR`.

## Depth / pose — measured on a MacBook M1 Pro 32 GB (2026-11-30)

| Model | Source, license | Size | Measured speed | Notes |
|---|---|---|---|---|
| **Video Depth Anything Small** (vits, 28.4 M) | `depth-anything/Video-Depth-Anything-Small` (HF) + GitHub code pinned at `4f5ae23`, Apache-2.0 | 116 MB | MPS fp32: **0.12 s/frame** at `--input-size 392`, 0.27–0.35 s/frame at 518 · CPU 518: 1.12 s/frame | temporally consistent (no flicker); Large is CC-BY-NC ⇒ not used |
| **MediaPipe Pose Landmarker** full | Google, Apache-2.0 (`storage.googleapis.com/mediapipe-models`, sha256 checked) | 9.4 MB (lite 5.8 · heavy 30.7) | CPU: 0.02–0.04 s/frame | 33 points per person, up to 6 people; DWPose left for P3 if a closer match to Wan Animate is needed |

Install: `setup-env.py install` creates `.packages-venv/dance-to-video` (Python 3.13, uv if present; torch 2.15,
mediapipe 1.2.3, librosa 0.11, beat_this pinned to a commit — the package's `requirements.txt`) and downloads the
models into `.packages-cache/dance-to-video`. It does not touch the repo's `.venv`, the system, or `~/.claude`.
Machines without MPS/CUDA still run on CPU (~1 s/frame: a 15 s block ≈ 6–7 minutes).
**GPU fallback** (not used in P1): `depth.py --device cuda` runs unchanged on any CUDA machine with the same
requirements installed — a rented GPU costs money, so approve the spend first.

**Anonymization gate** (`check-anonymity.py`, runs after every depth/pose): fps + frame count + length match the
original; the depth has no colour (|R−G|, |G−B| ≤ 8); YuNet at threshold 0.6 looks for faces on 48 sample frames — the
output may show a face on ≤ 5 % of frames; the output has no audio. Control: feeding the original video itself to the
gate ⇒ FAIL (faces 98 %, colour difference 174, audio still present).

**Tempo from motion**: stock video is usually silent ⇒ BPM + eight-count are estimated from the torso bounce + wrist /
ankle hits (`points.json`), labelled `from-motion`, downbeat unknown. Synthetic videos at 96–140 BPM: error ≤ 0.2 %.
**On real video it is weak**: 5 Commons clips with music on the same segment — only 1/5 within ±4 % (Yoruba, after
halving), 4/5 off by 8–25 %; confidence (autocorrelation) 0.02–0.14. ⇒ Library BPMs are **estimates**; before using
one for a song, a person counts by ear and locks it: `library.py set-tempo <id> --bpm <bpm> [--start <seconds>]` — the
listen-and-count step: `listen-count.py watch <id>` / `listen-count.py tap`.
ffmpeg without `drawtext` (Homebrew on Mac) ⇒ `listen-count.py watch` draws the count with 8 digit images + an
`overlay` switched on per beat (the fallback layer of `packages/_shared/text_overlay.py`, see the drawtext section of
the sketch-to-video package README); no crash.

## Previs — tools, speed (MacBook M1 Pro, 2026-11-30)

**Three.js 0.186.1 in headless Chrome via node + puppeteer-core 25.15.0** (pinned in `previs/package-lock.json`,
installed into `.packages-cache/dance-to-video/previs-node`, ~54 MB). Not Blender: it is rarely installed already
(~1 GB), while node + Chrome usually are. Python computes **every frame** (camera position, look-at point, beat, cuts
— `_camera_path.py`) and the page only draws ⇒ deterministic, beat alignment checked by tests; WebGL runs on
SwiftShader (CPU), so there is no GPU dependency.

| Task | Measured | Notes |
|---|---|---|
| previs of a 12 s block, 1280×720, with the beat-grid HUD | 0.048–0.049 s/frame · 288 frames ≈ 16 s | output frames = round(block length × 24) exactly; cuts ≤ ½ frame off the beat |
| ref A (previs 960×540 + compose) | 0.03 s/frame | |
| ref B (stick figure standing in the scene, 1280×720) | 0.05–0.055 s/frame | loads one stick image per frame through a local server |

## Compose ref — 2 layouts to A/B in P3

Seedance through the API: each reference **type** is ≤ 15 s ⇒ choreography + camera are merged into **one** video
(block ≤ 15 s); the block's music is inside the video + a separate `.music.wav` for `--audio`. Both layouts: cropped
close to the dancer from the pose joint points (`_dancer_box.py`), exact frame count.

| | A `side-by-side` (suggested default) | B `overlay` |
|---|---|---|
| Image | left: choreography depth (static camera), right: previs camera; 1920×540 | pose stick figure standing in the middle of the previs scene, always facing the camera, background keyed transparent; 1280×720 |
| Why test it | the moves read fully on every frame; "who dances what" is separate from "where the camera goes" — like R6's original presentation | the model sees exactly the target frame (shot size, angle, cuts) with a dancer inside — like a clay render with an actor |
| Risk | the model must understand left panel = motion, right panel = camera (the prompt says so); each panel gets ½ the resolution | a flat card: wide shots make the dancer small, high/low angles distort the stick figure; missing pose frames ⇒ empty scene; the stick figure has no body volume |

B uses the stick figure (not depth) because a luma key on depth catches the floor near the camera + foreground objects
(measured 2026-11-30 on `mk-4702`: foreground flowers brighter than the dancer hid the dancer); `--overlay-from depth`
is still there for a depth-vs-depth A/B. P3: same block, same prompt, same seed if possible — score the move match
(clip pose ↔ `points.json`) + correct shot size / cuts.

## Generate, QA, edit (P3)

```bash
S=packages/dance-to-video/scripts
python3 -I $S/generate-blocks.py mv/<slug> [--blocks 2,3] [--layout A|B|C|A,B] [--takes 1] [--res 480p] [--ab]   # DRY RUN
python3 -I $S/generate-blocks.py mv/<slug> … --submit --yes     # real submit: gate passes + you approve the total (cremi-submit.py, cap)
python3 -I .claude/skills/mv-render-cremi/scripts/cremi-submit.py poll mv/<slug> --jobs dance/jobs.jsonl --wait
python3 -I $S/dance-qa.py mv/<slug> [--blind]               # ★ dance/qa/dance.md, picks.json, blind copies
python3 -I $S/join-blocks.py mv/<slug> [--sing 1=clips/S01.mp4] [--run]   # edit/edl.json → assemble-mv.py assemble / export
```

**Generate** (`generate-blocks.py`): each dance block × layout × take ⇒ one job line in the `cremi-submit.py` format
(lane cremi, Seedance 2.5 480p by default): `--video` the block's composed ref, `--audio` the block's music slice,
`--ref-image` the character sheet (+ look sheet) marked `approved`. The prompt (`dance/prompts/<id>.txt`, English): one
paragraph describing @Video1 for the layout (A: left depth panel = moves, right previs panel = camera; B: stick figure =
moves, clay scene = camera; C: depth in the scene), the character from @Image, per-shot timestamps (size, angle,
camera) from the shot plan, "always bounce down on every beat", clear moves, never end on arms raised + a static
camera. **DRY RUN by default**: prints the commands, the `--quote` quote (placeholders of the same length — adding the
sheet images does not change the price, measured 2026-11-30), the **TOTAL cost table** (dance + H3 singing + sheets
still to draw), and the gate: 3 no cap · 4 over the cap · 5 missing price · 6 missing file / sheet not approved. A real
submit happens only when the gate passes + `--yes`, and goes through `cremi-submit.py upload → quote → submit` (same
`credit_cap`, same `spend-log.jsonl`). The cremi CLI / MCP has **no seed** ⇒ the seed cannot be locked across the A/B
branches.

**Paid A/B plan** (`--ab` ⇒ `dance/ab-plan.md`, WAITS for your approval): same block, same music + sheet, same prompt
except the @Video1 paragraph; 2 takes per cell (makes up for the missing seed). Default proposal A vs B × blocks 2, 3
× 2 takes = 8 runs × 202 cr = **1,616 cr** (Seedance 2.5 480p, 12 s block, `--quote` 2026-11-30); adding C (depth in
the scene, background not removed) ⇒ 12 runs = 2,424 cr. Scoring: move match · shot size · cuts · taste (flags) ·
human eyes (blind copies).

**QA** (`dance-qa.py`): clip pose (pose.py, package venv) → 8 joint angles (elbows, shoulders, hips, knees) sampled 4
per beat on the block's beat grid, compared with the original choreography (library joint points through the join plan,
or the self-filmed video) by Pearson correlation per eight-count, lag ±¼ beat, also trying the mirrored version. An
eight-count passes at ≥ 50 · a block passes with ≥ 75 % of its eight-counts + a person detected on ≥ 70 %. Red flags:
an eight-count **standing still** (angles < 8°/beat or the whole frame unchanged), **few moves** (< 50 % of the
original choreography's energy), **ends arms raised + static camera** (last beat hands above the head + frame edge
unchanged for 1.5 s). Shot size is measured from the joint points (ankles / knees / hips visible) vs the shot plan
(≥ 70 % of shots in the right group); cuts detected on the clip (`beat_cut_qa`) vs the shot-plan cuts ±2 frames
(≥ 80 %); any cut > 1 frame off the beat ⇒ red flag. The thresholds are PROVISIONAL — tune them after the first paid A/B.

**QA dry run on FAKE data** (2026-11-30, fake song at 120 BPM, block 2 — the fake output clips were taken from the P2
choreography depth / previs itself; **it checks the MECHANISM, not real quality**):

| fake clip | match per eight-count | reading |
|---|---|---|
| depth of the right block's choreography | — / 94 / 84 | match; eight-count 1: pose detected on 38 % (depth) ⇒ not measured |
| right depth, mirrored | 73 / 94 / 87 | mirror recognised (`mirrored: true`) |
| depth 1 beat off | 34 / 23 / — | drops sharply ⇒ the measure is sensitive to timing |
| depth of another block | 0 / 0 / 0 | wrong choreography |
| previs (no person) | — / 19 / — | MediaPipe "sees" a person in the clay column on 91 % of frames, but it does not match |
| 12 s still frame | — / — / — | 🔴 standing still ×3 (image unchanged) |

Cuts: previs — 3 / 4 shot-plan cuts detected (±2 frames), 0 ms off the beat; static-camera depth — 0 cuts, edge = 0
⇒ "static camera". Limit: when the original choreography has sparse person detection (e.g. `mk-42230`, 57 % of frames),
that eight-count cannot be compared — it gets a yellow flag, it is not scored blindly.

**Join + post** (`join-blocks.py`): blocks in song order; dance blocks take the ★ clip (`dance/qa/picks.json`) > a
downloaded clip > black frames; sing blocks take `--sing i=clip` (H3 lip-sync lane through mv-video-prompt) — default
`clips/block-NN.mp4`. Seam = block boundary = downbeat of an eight-count, hard cut; re-checked with `beat_cut_qa`.
Measured 2026-11-30 on a fake assembly: 3 / 3 image changes detected at the seams, 0 ms off the beat. Raising the
resolution — options only, nothing runs: (1) 0 credits: ffmpeg lanczos to 1080p at edit time; (2) generate at 720p
(461 instead of 202 cr per 12 s block); (3) an AI upscaler (e.g. Topaz Astra) on the ★ take — paid outside the cremi
CLI, your call.

## 0-credit dry run

P2 (fake song at 120 BPM → 2 sing blocks + 4 dance blocks of 12 s; real library):

```bash
S=packages/dance-to-video/scripts
python3 -I $S/make-test-song.py mv/test-p2 --bpm 120 --sections intro:2,verse:3,chorus:6,verse:3,chorus:6
python3 -I $S/dance-script.py mv/test-p2 --sing verse --skip intro          # prints: needs 12 eight-counts of choreography
for L in depth pose; do python3 -I $S/pick-choreo.py --song mv/test-p2/song.json --phrases-needed 13 --dancers 1 \
  --energy 4-5 --out mv/test-p2/dance/choreo.json --type $L --render mv/test-p2/dance/choreo.$L.mp4; done
python3 -I $S/dance-script.py mv/test-p2 --sing verse --skip intro --long-take 5
python3 -I $S/previs.py mv/test-p2 --blocks 2,3 && python3 -I $S/compose-ref.py mv/test-p2 --blocks 2,3
python3 -I $S/cost-table.py mv/test-p2 && python3 -I $S/status.py mv/test-p2
python3 -I $S/generate-blocks.py mv/test-p2 --blocks 2,3 --layout A,B --takes 2 --ab     # P3: dry run + A/B plan
python3 -I $S/dance-qa.py mv/test-p2 --blocks 2 --clip <fake clip>,… --note "FAKE DATA" && python3 -I $S/join-blocks.py mv/test-p2
```

P1:

```bash
S=packages/dance-to-video/scripts; PY=.packages-venv/dance-to-video/bin/python
python3 -I $S/make-test-data.py mv/dance-test                       # 124 BPM beat video (ffmpeg) + sample library
$PY $S/measure-tempo.py mv/dance-test/beat-124.mp4                  # → 124.02 BPM, 5 eight-counts
python3 -I $S/library.py --library mv/dance-test/library find --bpm 128
$PY $S/depth.py <video with a person> && $PY $S/pose.py <video> && $PY $S/check-anonymity.py <video> <video>.depth.mp4
python3 -I $S/pick-choreo.py --bpm 120 --seconds-needed 30 --render mv/dance-test/joined.depth.mp4   # real library
```
