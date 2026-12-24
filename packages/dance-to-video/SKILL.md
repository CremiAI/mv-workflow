---
name: dance-to-video
description: Use only when working in the cremi-mv-workflow repo (Cremi MV workflow, projects in mv/<slug>/). Makes a dance MV / dance scenes from REAL CHOREOGRAPHY — the moves come from a video of real dancers (turned into depth or a pose stick figure for anonymization), the AI only swaps the dancer for your character. Includes — a free-license choreography library (filter by BPM including half/double tempo, energy, number of dancers; downloads approved one at a time; several segments soft-joined on the beat), video → depth / pose locally on a Mac, BPM + eight-count measurement, listen-and-count to lock the BPM (tap tempo), syncing a self-filmed video with the song, a previs script (4×8 blocks ≤ 15 s, sing scenes between dance, camera plan cutting on bar lines), Three.js clay-render previs, one composed reference video per block (2 layouts to A/B), routing for 4 use cases (no music → your own Suno, no choreography → the library, no / existing character → sheet from the template, group = one group sheet), --quote cost table, Seedance 2.5 generation per block through the money gate (dry run by default), A/B plan, QA for move match + taste flags + shot size + cuts, joining blocks → mv-edit. OPTIONAL package (enable with scripts/packages.py). Use when you say "dance to video", "dance MV from real choreography", "put the choreography on a character", "dance video to depth", "choreography library", "pick choreography for a song", "measure the BPM of a dance video", "count the eights of a dance", "dance previs", "clay render", "dance shot plan", "4x8 block", "compose a dance reference video", "quote a dance MV", "generate dance scenes", "move-match QA", "join dance blocks".
---

# dance-to-video — dance MVs from real choreography

Whole-package design (4 use cases, 6 blocks, which phase does what): [README.md](README.md). Included: **block ①
library, ② depth/pose (P1), ③ script + previs, ④ compose ref (P2), ⑤ generation per block (dry run by default), ⑥ QA,
block joining (P3)**, routing for all 4 use cases, a total cost table. Never write generation commands yourself: every
command that costs credits goes through `generate-blocks.py --submit` → `cremi-submit.py`.

Run every command from the **repo root**. `S=.claude/skills/dance-to-video/scripts` once the package is enabled (or
`packages/dance-to-video/scripts`). Standard-library scripts run with `python3 -I`; depth / pose / tempo measurement run
with **`PY=.packages-venv/dance-to-video/bin/python`** (Windows: `.packages-venv/dance-to-video/Scripts/python.exe`).
No venv yet: `python3 -I $S/setup-env.py` (check, no network) → ask the user **once** (~1.4 GB) →
`setup-env.py install`. Previs needs node + Chrome + `previs.py install` (~54 MB of npm, ask once).

## Example

```text
Make a dance MV from this song: ~/Music/my-song.mp3. I have a character but no choreography.
```

Measures the BPM, proposes freely licensed choreography that fits it, and builds the previs. Generation is a dry run
with a cost table until the user approves the spend.

## Step 0 — ask once: what do you have?

Music (your own file — **never** taken from a dance video)? Choreography (self-filmed / picked from the library)?
Character (an approved sheet)? Then: `python3 -I $S/status.py mv/<slug> [--has-music yes|no] [--has-choreo …]
[--has-character …]` — prints the use case, the extra branch, and the next steps with their commands. Several things
missing ⇒ go in the order music → choreography (picked for the music) → character.

| Branch | Missing | Do |
|---|---|---|
| 2 | music | [references/suno-music.md](references/suno-music.md): you make it on Suno with your own account (no official API; the agent does **not** sign up and does **not** pay) → `mv/<slug>/audio/` → mv-song-analysis |
| 3 | choreography | `dance-script.py` prints how many eight-counts are needed → `pick-choreo.py` (library) — or you film it yourself → `sync.py` |
| 4 | character | `suggest-character.py mv/<slug>` (3 suggestions) → ★ pick → `--pick N --name … [--outfit …] [--makeup …]` → sheet prompt + live price. **No drawing**; draw through mv-character-sheet once you approve + there is a cap |
| 1 | — | all three present ⇒ (optional) redraw with the dance template: `suggest-character.py mv/<slug> --from <key> [--outfit …] [--makeup …]` (keeps the identity, adds a dance look) → blocks ③④⑤⑥ |

Group dance (choreography with ≥ 2 dancers, or `--dancers N`): **ONE group sheet** `type: group, members: N`, different
faces — not N separate sheets. Generation prefers the group sheet automatically when a block has ≥ 2 dancers.

## Hard rules

- **Choreography sources** only: free-license stock (Mixkit Free, Pexels, Pixabay), Wikimedia Commons CC0 / CC BY / PD
  and only folk / traditional dance (video license ≠ rights to the dance), or self-filmed (record the dancer's written
  consent: `--yes`). **No** TikTok, Instagram, creators' YouTube — the schema rejects them.
- **Download**: `library.py download <id>` prints the source + license + a code, exits 3. ONLY when the user agrees to
  **that id**, run `download <id> --code <code>`. One id at a time; no download loops. Depth / pose are **silent**;
  once they are done, delete the original video.
- **Money**: `generate-blocks.py` is a DRY RUN by default (commands + `--quote` + total cost table + gate). A real submit
  only when you approve the total + `project.json` has a cap: `--submit --yes` → `cremi-submit.py` (same cap, same
  spend log). Character sheets: `cremi-spend.py`. The paid A/B plan (`--ab`) is a figure for you to APPROVE, never run
  on its own.
- **Dance-scene taste**: lots of clear moves, coherent, on the beat; **never** end a block on arms raised + a long static
  camera (`dance-script.py` warns when the last beat of a block is an arms-up pose — shift it with `--skip-phrases`).

## Block ③ — previs script

```bash
python3 -I $S/dance-script.py mv/<slug> [--sing verse,pre-chorus] [--skip intro,outro] [--long-take 3] [--skip-phrases 1]
python3 -I $S/pick-choreo.py --song mv/<slug>/song.json --phrases-needed <N printed> [--dancers 1] [--energy 3-5] \
    --out mv/<slug>/dance/choreo.json --render mv/<slug>/dance/choreo.depth.mp4     # then run it again exactly with
    # --type pose --render mv/<slug>/dance/choreo.pose.mp4 (layout B needs it), then rerun dance-script.py
python3 -I $S/previs.py mv/<slug> [--blocks 2,3]     # ★ watch dance/previs/block-NN.previs.mp4
```

- Beat grid from `song.json` (`packages/_shared/beat_grid`). Sing ↔ dance boundaries are rounded to the **nearest
  eight-count boundary**. A dance block = 4 eight-counts (32 beats); at slow tempos 3 / 2 eight-counts to stay
  **≤ 15 s**, split evenly (no tail block of 1 eight-count < 4 s).
- Choreography is placed by **beat index** (sing blocks in between do not use up choreography); joined segments
  cross-fade softly with `--soft-join 0.5` beats, the fade centred exactly on the join beat. Self-filmed:
  `--self-filmed <synced depth>` (choreography seconds = song seconds).
- Shot plan: cut on the first beat of a bar (multiples of 4), shots of 4–8 beats, full body on ≥ 60 % of the beats,
  close-ups ≤ 4 beats, open a block that follows a sing scene with a full-body shot, the last shot always has a moving
  camera. ★ **Review `dance/shot-plan.md`** before the previs.
- Sing scenes: `sing` blocks go to the mv-video-prompt lip-sync lane (H3); switch exactly on the downbeat of an
  eight-count.

## Block ④ — compose 1 reference video per block

```bash
python3 -I $S/compose-ref.py mv/<slug> [--blocks 2,3] [--layout side-by-side|overlay|both] [--overlay-from pose|depth]
python3 -I $S/cost-table.py mv/<slug> [--model "seedance-2.5:480p,720p"] [--takes 2]   # ★ you approve the price
```

Outputs `dance/ref/block-NN.side-by-side.mp4` (A: depth ‖ previs, 1920×540), `block-NN.overlay.mp4` (B: pose stick
figure standing in the middle of the previs scene, 1280×720), `block-NN.music.wav`. Every output: the block's exact
frame count, ≤ 15 s, with music; cropped close to the dancer from the joint points. Why 2 layouts + their limits:
README §Compose ref. P3 A/Bs the two layouts on the same block with the same prompt.

## Blocks ⑤⑥ — generate, QA, join (P3)

```bash
python3 -I $S/generate-blocks.py mv/<slug> [--blocks 2,3] [--layout A|B|C|A,B] [--takes 1] [--res 480p] [--ab]  # ★ DRY RUN
python3 -I $S/generate-blocks.py mv/<slug> … --submit --yes          # only once you approve the total cost table + there is a cap
python3 -I .claude/skills/mv-render-cremi/scripts/cremi-submit.py poll mv/<slug> --jobs dance/jobs.jsonl --wait
python3 -I $S/dance-qa.py mv/<slug> [--blind]       # ★ dance/qa/dance.md; you score the blind copies before opening .key.json
python3 -I $S/join-blocks.py mv/<slug> [--sing 1=clips/S01.mp4] [--run]   # edit/edl.json → mv-edit assemble-mv.py
```

- Show the user `dance/dry-run.md` (TOTAL cost table: dance + singing + sheets) and `dance/ab-plan.md` BEFORE any
  submit. `generate-blocks.py` exit codes: 0 pass · 3 no cap · 4 over the cap · 5 missing price · 6 missing ref /
  sheet not approved.
- Default layout A (side by side) until the paid A/B has a result; the winner becomes the `--layout` default.
- QA: an eight-count passes at ≥ 50, a block at ≥ 75 % of its eight-counts; red flags (standing still, few moves, ends
  arms raised + static camera) ⇒ do not pick that take. An eight-count shown as "—" could not be measured (pose
  detected < 60 %) — say so, never count it as a pass. The thresholds are PROVISIONAL.
- Sing blocks: H3 lip-sync clips made through mv-video-prompt, brought in with `--sing i=clip`. Upscaling: only list
  the 3 options (README §Generate, QA, edit), never run a paid service.

## Extras

- **Lock the BPM by ear** (library BPMs are estimated from motion — weak): `listen-count.py watch <id>` (a preview with
  clicks + a 1–8 count) → off ⇒ `listen-count.py tap [--play <file>] --id <id>` → prints the `library.py set-tempo`
  command for a **person** to run.
- **Self-filmed video**: `sync.py <video with audio> <music>` → a silent copy where video seconds = song seconds →
  depth/pose on that copy.
- **0-credit dry run**: `make-test-song.py mv/test-p2 --bpm 120` (fake song: drums + bass + song.json) → the flow above.

## Library (block ①) and depth / pose (block ②) — P1

```bash
python3 -I $S/library.py find --bpm <song bpm> [--dancers N] [--energy 3-5] [--min-length 15]
python3 -I $S/library.py download <id>      # ★ the user approves this id → download <id> --code <code>
$PY $S/ingest-library.py <id> [--segment 0-30]  # trim → pose → tempo → depth → anonymization gate → preview → delete the original
$PY $S/measure-tempo.py <video>; $PY $S/pose.py <video>; $PY $S/depth.py <video> [--input-size 392|518]
$PY $S/check-anonymity.py <video> <video>.depth.mp4   # exit 0 PASS · 2 FAIL; ★ look at .anonymity.jpg (dancer recognisable: do not send)
```

Metadata + previews: `packages/dance-to-video/library/` (git). Depth/pose videos: `mv/_dance-library/` (not in git).
Missing on this machine ⇒ rebuild only the entries you need, one approved download at a time (`library.py download
<id>` → `ingest-library.py <id>`); never re-download in bulk.

## Getting the names right

Depth map (grey: near is bright, far is dark) · pose stick figure (joint points joined into sticks) · eight-count
(8 beats) · 4×8 block (32 beats ≈ 15 s at 128 BPM — one Seedance call) · previs / clay render (a scene of plain
blocks, people are cylinders, the camera follows the shot plan) · composed ref (one reference video merging
choreography + camera + music, because the API caps each reference type at 15 s).
