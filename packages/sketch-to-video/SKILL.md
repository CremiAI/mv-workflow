---
name: sketch-to-video
description: Use only when working in the cremi-mv-workflow repo (Cremi MV workflow, projects in mv/<slug>/). Makes a 10–20 s vertical "STORYBOARD ↔ FINAL" split-screen reel — on top a director-style pencil storyboard sheet (sketch panel, camera setup diagram, framing, camera settings, notes, shot number), below the AI final; 0.4–1.4 s cuts exactly on the beat, both halves change picture on the same frame. One ~4 s clip per camera setup through the cremi CLI; the fast cutting happens in the edit with local ffmpeg. Includes a cut-on-beat QA that measures the offset of every cut. OPTIONAL package (enable with scripts/packages.py). Use when the user says "sketch to video", "storyboard to final", "split-screen storyboard reel", "pencil storyboard sheet", "storyboard sketch reel", "split screen storyboard vs final", "fast cuts on the beat for a reel".
---

# sketch-to-video — pencil storyboard sheet ↔ final reel, cut on the beat

Format: vertical 9:16 reel, the top half shows the storyboard sheet of the running shot, the bottom half the final.
9–10 camera setups, 12–14 shots, shots of 1–2 beats, the last shot held for 6–8 beats. The value is in **the storyboard
sheet as a shooting guide** and **the cutting rhythm**, not in the video model. Run it on its own (short reel), not
through `mv-make`.

Run every command from the **repo root**. `S=.claude/skills/sketch-to-video/scripts` once the package is enabled (or
`packages/sketch-to-video/scripts` — the same files). The scripts are standard-library Python + ffmpeg, `python3 -I`.

## Example

```text
Make a sketch to video reel from this song: ~/Music/my-song.mp3
```

Asks for the idea, the music section and the cap, then writes the shot list and `reel/cut-plan.md` for approval. The
result is `edit/reel.mp4`: pencil storyboard on top, final shot below. A free run on test data is in
[README.md](README.md).

## Inputs / outputs (`mv/<slug>/`)

| File | Written by | |
|---|---|---|
| `audio/<song>` + **`song.json`** | `project.py create --song` + mv-song-analysis | `beats_ms`, `downbeats_ms`, `bpm_felt` |
| **`reel/shot-list.json`** | Claude writes it, a person approves | camera setups + shot sequence — format [shot-list-json.md](references/shot-list-json.md) |
| `reel/cut-plan.json`, `reel/cut-plan.md` | `plan-cuts.py` | window, cuts on the beat, seconds needed per clip |
| `edit/edl.json`, `edit/edl-storyboard.json` | `plan-cuts.py` | two mv-edit EDLs with the same segments (FINAL / STORYBOARD) |
| `reel/prompts/sheet-<setup>.txt`, `image-commands.sh` | `build-reel-prompts.py` | sheet prompts + commands through the money gate |
| `prompts/video/jobs.jsonl` | `build-reel-prompts.py` | one job per setup for mv-render-cremi |
| `reel/sheets/<setup>.png` → `-framed.png`, `.mp4` | cremi image → `frame-storyboard.py` | model-drawn sheet → numbered sheet + still video |
| `reel/frames/<setup>.png` | mv-image-prompt | real frame with NO text, reference for the video model |
| `clips/<setup>.mp4` | mv-render-cremi | one clip per setup |
| **`edit/reel.mp4`** + `reel/layout.json` | `split-screen.py` | the split-screen reel, workflow source metadata |
| `qa/beat-cuts.md/json` | `qa-reel.py` | PASS / FAIL |

## Money

One credit cap per project, as for every `mv-*` skill: ask **once** before the first paid step and record it with
`python3 -I .claude/skills/mv-make/scripts/project.py cap mv/<slug> <credits> --note "…"`. Images go through
`cremi-spend.py` (commands pre-written in `image-commands.sh`), clips through `cremi-submit.py submit --yes`. Never
type `cremi image|video` directly. 0-credit quote: `cremi-submit.py quote` (`--quote`); image prices are read live
from `cremi tools`. Estimate for a 9-setup reel (live prices on 2026-11-29 — always quote again): 9 sheets + 9 frames
~230 credits, plus 9–10 clips of 4 s.

## Workflow

0. **Session start — ask everything at once**: the idea in short ("who does what where"), a 10–20 s music section
   (the client's music / licensed), **fictional** characters and places (mv-character-sheet character sheet,
   mv-design-sheets location sheet if any), final aspect (16:9 by default), credit cap.
   `project.py create mv/<slug> --song <file>`.
1. **Music → beat grid**: mv-song-analysis → `song.json`. Confirm `bpm_felt` by ear. Testing the machinery without a
   real song: `python3 -I $S/make-test-data.py mv/<slug>` (click track + matching song.json + testsrc clips, 0 credits).
2. **Shot list + cut plan**: write `reel/shot-list.json`:
   - 8–10 setups, each setup is ONE camera placement (POV, back-mounted, high angle, close insert, locked-off, low
     angle held long).
   - One "buffer" setup reused 3–4 times between the inserts.
   - `n_beats` 1–2 per shot; the last shot `"hold": true`, 6–8 beats.

   `python3 -I $S/plan-cuts.py mv/<slug> [--from <seconds>]` puts the first shot on a downbeat, every cut on a beat,
   non-held shots < 1.5 s (longer ⇒ beats lowered automatically, with a warning). The k-th use of a setup takes the
   next slice of its clip. **★ Approve** `reel/cut-plan.md`.
3. **Storyboard sheets**: `python3 -I $S/build-reel-prompts.py mv/<slug>` writes the 5-panel sheet prompts
   ([storyboard-sheet-template.md](references/storyboard-sheet-template.md)), `image-commands.sh`, the video jobs, and
   prints the estimated image price.
   - Preview the layout for 0 credits: `python3 -I $S/frame-storyboard.py mv/<slug> --draft`.
   - **★ Approve** prompts + price ⇒ `cd mv/<slug> && bash reel/prompts/image-commands.sh` (costs credits, through
     the gate).
   - Then `frame-storyboard.py mv/<slug>` (stamps the `#NN` number on the model's sheets). **★ Approve**
     `reel/sheets/*-framed.png`.
4. **Reference frame** (a real image, no text) per setup: mv-image-prompt → `reel/frames/<setup>.png`. Run
   `build-reel-prompts.py` again so the video jobs get the image. **The storyboard sheet never goes into the video
   model** (the text and grid leak into the clip).
5. **Clips**: `cremi-submit.py upload` → `quote mv/<slug>` (0 credits) → **★ approve the price** →
   `submit mv/<slug> --yes` → `poll --wait`. Output `clips/<setup>.mp4` (mv-render-cremi). **★ Clip triage** with
   mv-clip-qa (face, clothes, hands, stray text).
6. **Edit + split-screen**: `python3 -I $S/split-screen.py mv/<slug>` — calls `assemble-mv.py assemble` (mv-edit)
   twice with the same segments ⇒ `edit/final.mp4`, `edit/storyboard.mp4`, then stacks them 1080×1920 with labels ⇒
   `edit/reel.mp4`.
7. **QA**: `python3 -I $S/qa-reel.py mv/<slug>` — exit 0 PASS / 1 FAIL. **★ A person watches** `edit/reel.mp4`.
8. **Hand-over**: `project.py source mv/<slug>/edit/reel.mp4` prints the branch / version / commit that made the file.

## Cut-on-beat QA (thresholds)

- Every cut: |offset from the nearest beat| ≤ 1 frame at 24 fps (41.7 ms). Assembly is frame-accurate, so what is left
  is frame rounding (≤ 20.8 ms).
- Non-held shots < 1.5 s.
- Sync: the STORYBOARD panel changes sheet on the very frame the FINAL panel changes setup, with no unpaired change.
- Three layers measured: the plan (EDL), the assembled video (frame-to-frame RGB difference on the FINAL panel; or
  `--cuts-json` with the output of mv-clip-qa's `measure-cuts.py`), sync of the two panels.

## Source (provenance)

Each script appends a `workflow_log` entry to `project.json`: `{at, step: "sketch-to-video <step>", branch, version,
commit, dirty, package, package_version}`. `cut-plan.json` and `qa/beat-cuts.json` carry a `workflow` block.
`edit/reel.mp4` carries the metadata `comment = "cremi-mv-workflow <branch> <version> <commit>"` (mv-edit also writes
it into `final.mp4`/`storyboard.mp4` on export).

## Rules

- Characters, places and products are **fictional or the client's own**. Do not copy real people, real brands, or the
  images/clips/music of a reference reel. When publishing, turn on the AI-content label: the "storyboard ↔ final"
  format is easy to mistake for real footage.
- One clip per setup, one continuous shot, no cuts inside the clip. The fast cutting happens in the edit (models often
  miss a cut requested inside a clip).
- A clip under 4 s is still billed as 4 s ⇒ reuse the buffer setup many times; an insert takes the most dynamic part
  (edit `in` in the EDL).

## Terms

| Term | Meaning |
|---|---|
| **Setup** | one camera placement; one setup can serve several shots (buffer setup) |
| **Shot sheet** | one sheet per setup: sketch, camera setup diagram, framing, settings, notes |
| **Camera setup diagram** | top/side view: where the camera stands, which way it moves |
| **Snorricam / back-mount** | camera mounted on the person, the person stays centred, the background slides |
| **POV** · **Insert** · **Locked-off** | first-person view · short detail close-up · locked camera |
| **Cut on the beat** | a cut that lands exactly on a beat |
| **Split-screen BTS** | the "process ↔ result" comparison format |

## Reviewer

| Stop at | Show you | You do |
|---|---|---|
| step 2 | `reel/cut-plan.md` | shot count, pace, buffer setup, held shot |
| step 3 | sheet prompts + estimate, then the drawn sheets | approve image spend; approve the sheets |
| step 5 | the `quote` total, then the clip contact sheet | approve clip spend; pick takes |
| step 7 | `qa/beat-cuts.md` + `edit/reel.mp4` | watch the split-screen reel |

Which video model to use is still an open question (not measured yet; ~900 credits to measure): [README.md](README.md).
