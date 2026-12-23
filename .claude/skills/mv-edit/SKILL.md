---
name: mv-edit
description: Use only when working in the cremi-mv-workflow repo (Cremi MV workflow, projects in mv/<slug>/). Edits an AI music video from separate clips — EDL from the storyboard, each clip cut with a frame-accurate trim, deliberate transitions (dip, dissolve, flash), grade with the R1 looks, letterbox, export the 16:9 delivery file (CRF 18, maxrate 12M, AAC 256k, BT.709, exactly as long as the song) and cut 2–3 vertical 9:16 segments for Shorts. ffmpeg only, $0. Use when the user says "edit the MV", "assemble the clips", "cut on the beat", "add transitions", "color grade", "grade the video", "export the video", "make the Shorts", "make vertical cuts".
---

# mv-edit — assemble, transitions, grade, export

> **Repo check first.** This skill works only in a clone of
> [cremi-mv-workflow](https://github.com/CremiAI/mv-workflow), with commands run from the repo root: it calls
> the repo's scripts by path, and its paid steps rely on the repo's credit cap and money hook. If
> `.claude/skills/mv-make/scripts/cremi-spend.py` is not under the current folder: when the repo was just cloned, `cd`
> into it; otherwise stop and tell the user to clone the repo and open Claude Code or Codex in it (README → Install). Never run
> this skill's commands from a copy installed anywhere else.

$0 post-production lifts the rhythm and the finish; it CANNOT fix a drifting face, a warped hand or a mouth singing the
wrong word (AB-48) — a broken clip goes back to mv-clip-qa. The early lip-sync of H3 is fixed at the SOURCE: the
audio slice of a singing scene starts exactly at the vocal entry (mv-video-prompt, NG5-01); a clip that is still off by
a STEADY amount above the threshold gets measured and compensated by exactly the measurement (step 2b, safety net).

## Example

```text
Edit the MV, warm and dark, and cut two Shorts from the chorus.
```

Builds `edit/edl.json` from the storyboard, assembles and grades the approved clips, and exports `edit/mv.mp4`, exactly
as long as the song, plus two 9:16 files in `edit/shorts/`. 0 credits.

## In / out (project folder `mv/<slug>/`)

| File | Written by | |
|---|---|---|
| `storyboard.json` | mv-storyboard | `scenes[].audio_start_ms/audio_end_ms`, `chapter`, `section`, `locations`, `performance` |
| `clips/<id>.mp4` | mv-render-cremi | separate clips that passed mv-clip-qa (`qa/approvals.md` has no undecided line) |
| song | mv-song-analysis | `audio/<slug>.mp3` (or `song.wav`, `song/*.wav`) |
| **`edit/edl.json`** | `make-edl.py` → you edit | segments + transitions |
| **`edit/assembled.mp4` → `edit/grade.mp4` → `edit/mv.mp4`** | this skill | assembled · graded · delivery file |
| **`edit/shorts/*.mp4`** | this skill | 2–3 segments at 9:16 |

## Fixed layer order (NG3-08, Workflow v1 §01 step 7)

assemble + transitions → grade → letterbox → text (mv-lyrics-overlay, planned) → export `-maxrate 12M`.

## Workflow

Scripts live in `.claude/skills/mv-edit/scripts/`; run them with `python3 -I`.

1. **Assemble from the separate clips**, never from a pre-joined render: a joined file can cut a few frames late at
   every seam (NG2-01).
2. **Draft the EDL:** `make-edl.py <project> [--trim-head 0.5]`
   - Seam = scene boundary (already snapped to a downbeat when the scenes were split). Do not move seams to a downbeat at assembly: there is no material for it (MQ1-11); a cut that must land on the beat has to be a seam between two clips (STD-34).
   - `--trim-head`: drop the first 0.3–0.75 s of visual-scene clips that have a spare tail — AI clips start slowly (NG2-07). Lip-sync scenes must NOT slide.
   - `"slice"` of a singing scene comes from `clips/audio/slices.json` (cut-audio-slices.py): seconds from the scene edge to
     the edge of the slice the clip was generated from (= vocal entry − 50 ms). The cut still sits on the scene edge, on
     the beat; the gap before the vocals holds the clip's first frame (a shot without singing, not rendered separately).
     Gap > 0.75 s ⇒ frozen-frame warning, move the scene edge in the storyboard. A clip generated BEFORE the slices were
     cut (old clip cut at the scene edge) ⇒ warning, `slice` = 0.
   - `"lipsync_comp_ms"` of a lip-sync scene comes from the step 2b measurement (manifest), never typed by hand. A negative `"in"` was removed (0.3.1): `assemble-mv.py` refuses it.
   - Transition suggestions for template A (R2 §5.3): 4-frame flash into the chorus; 0.6 s dip to black on a chapter change; 0.8 s dissolve on a chapter + location change. At most 4–6 devices per song (NG2-09), hard cuts everywhere else.
2b. **Safety net — measure the lip-sync offset of each clip** (scenes with `performance: lipsync`, after mv-clip-qa,
   before assembly). The real fix is the slice edge (R5 item 7, NG5-01); this step only catches clips still off by more
   than the threshold:
   `.venv/bin/python -I .claude/skills/mv-edit/scripts/measure-lipsync-offset.py <project>` (Windows `.venv\Scripts\python.exe`)
   - R5 method (2026-11-26): per-frame lip gap (YuNet + MediaPipe FaceLandmarker, models in `models/`) against the
     vocals of the original song from the slice edge of the clip (`slices.json`; else `audio_start_ms`) (HDemucs),
     cross-correlation ±1 s, phrase scale. POSITIVE = mouth early ⇒ delay the picture by exactly the measurement.
   - The offset belongs to each generation, not to the lane: H3 clips cut at the vocal entry about +20…+40 ms, real
     singers +40 ms; 3 H3 clips of the 2026-11-26 test run (slice starting in a silence) +638 / +88 / +908 ms
     (edit window). The early mouth piles up at vocal entries after a silence (R5 item 7: T2 first half +490 ms, second
     half +124…+155 ms) ⇒ one compensation number for the whole clip is only approximate; only a slice that starts at the
     vocal entry removes the early mouth at the start of the clip.
   - Compensate only when readable and |offset| ≥ 80 ms (`--threshold`). Not readable (face < 10 % of the frame, seen in
     < 80 % of frames, vocals < 30 % of the window, r < 0.40, peak stuck at the ±1 s edge) ⇒ no compensation, check the
     frame sheet around phrase starts by eye. Single 5–15 s clips are readable only ~20 % of the time (R5) — a limit of
     the method.
   - Measure on the part of the clip used in the edit (the scene window), not the whole clip: the cut-off tail can be off
     by a very different amount (S02 2026-11-26: window +88 ms, whole clip +449 ms; compensating 449 ⇒ mouth 418 ms late).
     The `whole clip ms` column is only for comparison with R5.
   - Writes `manifest.jsonl` (`{"id", "lipsync_offset": {...}}`, the clip state does not change) and `edit/edl.json`
     `lipsync_comp_ms` (milliseconds). When `make-edl.py` runs again it reads the numbers from the manifest; a clip changed
     after it was measured ⇒ warning, measure again.
   - Checked 2026-11-26 on those 3 clips: after compensation, the assembled file measures −12 / −42 / +22 ms. One pass over
     3 clips of 30 s takes ~40 s CPU (the song's vocals are separated once and kept in `edit/.lipsync/`).
3. **You edit `edit/edl.json`** (see [references/cuts-and-transitions.md](references/cuts-and-transitions.md)): punch in `"zoom": 1.25` on takes ≥5 s; `"in"` per clip; change/remove transitions.
4. **Assemble:** `assemble-mv.py assemble <project>` → `edit/assembled.mp4` 1920×1080, 24 fps, exactly as long as the song. Try one stretch: `--t0 30 --t1 70 --size 640x360`.
5. **Grade** (R1 T1, NG1-06): `python3 -I .claude/skills/mv-edit/scripts/looks/apply-look.py warm-dark-single-source edit/assembled.mp4 edit/grade.mp4`
   - Slow: measured 2026-11-25 at 1080p ~4× the duration (30 s takes 2 minutes; a whole 4:00 song > 30 minutes, the
     intermediate file ~1 GB because CRF 18 does not cap the bitrate). Run it in the background with a timeout ≥ 60 minutes, or grade 30 s first: add `50 30` (start second, duration).
   - Template A → `warm-dark-single-source`; template B → `teal-orange` (NG1-07). Do not use `deep-black-high-contrast` (NG1-08).
   - One shared grade layer does not fix look differences between scenes (MQ1-17) — but our MVs are already more even than the references, so do not colour-match shot by shot (NG1-14). Chained i2v clips can come out brighter: correct them separately.
   - Without the R1 script: `assemble-mv.py export … --lut <look>.cube --grain 3` (LUT + grain only, no halation/vignette). Details in [references/color-grade.md](references/color-grade.md).
6. **Export:** `assemble-mv.py export edit/grade.mp4 edit/mv.mp4 [--letterbox 2.39]` (template A letterbox; NG3-05). With a text layer: `export --letterbox 2.39 --intermediate` → text → a final `export` without letterbox.
   - Source: `export` and `vertical` write `comment = "cremi-mv-workflow <branch> <version> <commit>"` into the file;
     `export` adds a `workflow` block to `edit/edl.json` and a `workflow_log` line to `project.json`. Read it back: `project.py source edit/mv.mp4`.
7. **Shorts 9:16:** `assemble-mv.py vertical edit/mv.mp4 edit/shorts/chorus1.mp4 --t0 55.9 --t1 85.9 [--cx 0.45]` — 20–45 s around the chorus, character and text inside the central safe area (D10).
8. **Check the file:** `python3 -I .claude/skills/mv-clip-qa/scripts/publish-gate.py <project> --mv edit/mv.mp4 --audio <song> --tech-only` — exactly as long as the song, ≥1080p, AAC ≥192k, BT.709 tags, LUFS. Then hand over to the full mv-clip-qa publish gate.

## Export rules (with sources) — [references/export.md](references/export.md)

- As long as the song, off by ≤1 frame; the video must not end before the song (MQ1-12, stage 0 C2). The script locks `-t` to the song; a clip shorter than its slot holds its last frame with a warning.
- CRF 18, `-maxrate 12M -bufsize 24M` because grain inflates the file (MQ1-13, NG1-10). Grain 3–4, not 7.
- AAC 256k set explicitly (the 128k default makes the audio poor — MQ1-14). BT.709 tags on the frames (`setparams`) — the `-color_*` flags alone give `unknown` (measured 2026-11-25).
- Size 1920×1080, SAR 1:1 (MQ1-15, C6). Clips of another size (e.g. 1408×800) are scaled with lanczos + edge crop; AI upscaling is not the default (MQ2-08).
- −14 LUFS / −1 dBTP is only RECORDED, not a gate yet (STD-53 not measured). Do not normalise the original song's loudness until that is decided.

## Approvals

- **After the EDL draft:** you approve the rhythm — where the transitions are, which takes get a punch-in, the clip in-points. Show the table of seams + transitions.
- **After assembly + grade:** you watch 30–60 s of the graded file (one verse + one chorus) before exporting the whole song; check skin for clipping in the flashes (AB-48).
- **Title card + Shorts:** you choose the text/song title, the 2–3 s title card position (NG3-10), the 9:16 segments.

## Say it right

| You might say | Term | Meaning |
|---|---|---|
| cut list | EDL | clip segments + timestamps + transitions |
| cut to the beat | cut on the beat | the cut lands on a beat |
| cut while moving | cut on action | cut in the middle of a movement |
| fade out and back in | dip to black / white | picture goes dark (white) for 0.4–0.8 s, then the new scene |
| two scenes overlapping | cross-dissolve | the old scene fades out while the new one appears |
| white blink | flash | 2–6 white frames on a strong beat |
| zoom in on a cut | punch-in | scale to 120–130 % to split a long take |
| slow then fast | speed ramp | speed change inside a take (not in the script yet: DaVinci/CapCut) |
| colour fix | grade / LUT / look | change the colours after assembly; a LUT is a ready-made colour table |
| film grain, glow | film grain · halation | post-production only, prompts do not produce it (NG1-05) |
| black bars top and bottom | letterbox 2.39:1 | cinema widescreen frame |
| average shot length | ASL / CV | mean / relative spread of shot lengths |
| standard loudness | LUFS / dBTP | perceived loudness / true peak |

## Assumptions

- Template A (Workflow v1 §02): one character, many scenes, no lip-sync, letterbox, warm dark grade. Template B: a one-take lyric video — no cuts, only a loop seam where a moving object hides it (NG2-15).
- The clips carry no location sound ⇒ no J/L-cuts (NG2-13). The audio is the original song laid on top.
- HyperFrames is for the text/effect layer (mv-lyrics-overlay, planned; NG3-02), not needed for assembly.
