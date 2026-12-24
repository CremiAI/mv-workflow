---
name: mv-clip-qa
description: Use only when working in the cremi-mv-workflow repo (Cremi MV workflow, projects in mv/<slug>/). Triages the separate clips of an AI music video and runs the gate before publishing. The machine only catches coarse defects (black frames, freezes, clips shorter than their slot, leaked 2×2 grids, wrong frame size) and makes a 12-frame contact sheet; a PERSON decides keep / reject / redo because no automatic score can tell good clips from bad ones yet. The publish gate has 6 gates + 10 scored items, the R1 colour gate, the R2 cut gate and a 30 s blind comparison against a reference MV with 5 viewers. $0. Use when the user says "QA the clips", "review the renders", "which clips need a redo", "check the MV before publishing", "score the MV", "pre-publish check", "blind test the MV", "blind comparison".
---

# mv-clip-qa — clip triage, pre-publish gate

> **Repo check first.** This skill works only in a clone of
> [cremi-mv-workflow](https://github.com/CremiAI/mv-workflow), with commands run from the repo root: it calls
> the repo's scripts by path, and its paid steps rely on the repo's credit cap and money hook. If
> `.claude/skills/mv-make/scripts/cremi-spend.py` is not under the current folder: when the repo was just cloned, `cd`
> into it; otherwise stop and tell the user to clone the repo and open Claude Code or Codex in it (README → Install). Never run
> this skill's commands from a copy installed anywhere else.

**Human eyes are the main gate.** ffmpeg pixel/motion scores cannot separate good clips from rejected ones, and real
black/frozen defects are under 1 % (MQ1-26); only the grid-leak detector could be calibrated (STD-17). The machine here
only points at where to look first.

## Example

```text
Which clips need a redo?
```

Scans `clips/`, makes a 12-frame sheet per clip in `qa/sheets/`, and lists them in `qa/approvals.md` for the user to
mark `keep`, `reject` or `redo`. The redo ids go to `qa/redo.txt`, which mv-render-cremi reads. 0 credits.

## In / out (project folder `mv/<slug>/`)

| File | Written by | |
|---|---|---|
| `clips/<id>.mp4` | mv-render-cremi | older copies `<id>.aN.mp4` are skipped |
| `storyboard.json` | mv-storyboard | scene window, to know whether a clip falls short of its slot |
| approved concept image / sheets | mv-concept, mv-character-sheet | put beside the clip when checking identity (RS2-29) |
| **`qa/clip-qa.jsonl`**, **`qa/sheets/<id>.jpg`** | `filter-clips.py scan` | coarse measurements + 12-frame sheet |
| **`qa/approvals.md`** | script → a person fills it in | Decision column: `keep` · `reject` · `redo`, Defect type column |
| **`qa/redo.txt`** | `filter-clips.py collect` | ids to render again → mv-render-cremi `--only` |
| **`qa/publish-gate.md`**, `qa/color.json`, `qa/cuts.json` | `publish-gate.py` | pre-publish gate |
| **`qa/blind-compare/`** | `blind-compare.py` | A.mp4, B.mp4, ballot, key |

## Workflow

Scripts live in `.claude/skills/mv-clip-qa/scripts/`; run them with `python3 -I`.

### 1. Clip triage (after each render batch)

1. `filter-clips.py scan <project>` — machine flags: `short-for-slot` (MQ1-12), `black` / `frozen` > 1 s (C3), `grid-leak` (MQ2-03), `frame-size`.
2. Claude reads each `qa/sheets/<id>.jpg` ($0, Read tool) and writes draft remarks into the Notes column: composition,
   who is in frame, extra people/twins, shirt/dog changing colour, a face different from the concept image. A still
   sheet does NOT show motion, lip-sync or hands warping while moving (MQ1-27) — that is the job of the person watching the clip.
3. `ai-multimodal` (Gemini, **costs money**, within the LLM cap): only to inspect sampled frames, never to judge motion or
   lip-sync; the judge must get both the reference image and the frames (MQ1-21). Not needed for MV #1.
4. **Stop: you watch the clips at normal speed**, fill in the Decision + Defect type columns using the 4 PD-36 groups.
   Checklist: [references/clip-defects.md](references/clip-defects.md).
5. `filter-clips.py collect <project>` → `qa/redo.txt`. While undecided lines remain, do not move on to mv-edit.
6. Redo: fix the image/prompt for the defect type (not only a new seed — NG4-07), then mv-render-cremi `quote --only …`.
   Look at the new take before calling it fixed: check it against the defect the user named, frame by frame, and say
   "better" for what passed and name what still fails. The same defect twice ⇒ no third blind redo: change the
   approach (reference, framing, model, or cut the shot) and quote it first (product rule since 2026-12-20).

### 2. Pre-publish gate (after mv-edit)

1. `publish-gate.py <project> --mv edit/mv.mp4 --audio audio/<slug>.mp3 --template A` — the machine measures: C2 as long
   as the song, C6 frame + audio, colour tags, LUFS (recorded only), D1 black opening, the machine part of C3, the R1
   colour gate (black p1 ≥2 · white p99 ≤200 · sharp area ≤30 % · sd L* ≥8), the R2 cut gate (on the beat ≥50 % ·
   median shot ≤3.5 s · CV ≥0.6 · ≥3 soft transitions). Output `qa/publish-gate.md`.
2. Cut gate failed: the machine number is a lower bound (NG2-14) ⇒ check by eye before concluding.
3. A person scores the rest: C1, C4, C5, the by-eye part of C3, the 10 items D1–D10 (pass ≥14/20) —
   [references/publish-gate.md](references/publish-gate.md).
4. Blind comparison: `blind-compare.py <project> --mv edit/mv.mp4 --ref <hit with the same template>` → 5 viewers watch
   A/B and fill in `qa/blind-compare/ballot.md`. Passes when your MV is picked to keep watching ≥2/5 and called cheap
   ≤2/5. Open `.key.json` once all ballots are in.
5. **Failing one gate ⇒ do not publish.**

## Measurement rules (with sources)

- A new score needs: a dumb baseline (floor), known positive cases (recall), a noise floor for binary flags — without them it is not a score yet (MQ1-41). Grid-leak detector: [references/grid-leak-calibration.md](references/grid-leak-calibration.md).
- Do not rebuild ffmpeg motion scores / AV-Align / face-region crops under another name (MQ2-19, STD-17, PD-68).
- Score at native resolution, not on thumbnails; do not rank by sharpness or amount of motion (AB-31).
- Comparison = blind pairs, ≥4 people, aggregated per scene before computing (AB-03, AB-08); a blind A/B with 6–8 samples is usually inconclusive (PD-23).
- Two AI judges both saying "pass" is not enough (RS2-37); a VLM checking "matches the spec" is right under 60 % of the time (RS2-19).
- The main character's face ≥2.5 % of the frame in scenes where the person must be recognised (NG4-13): R4's YuNet + SFace clip comparison script, or by eye.
- An automatic lip-sync score is only for ranking before/after, never an absolute threshold (STD-48). MV #1 has no lip-sync.
- A STEADY offset (mouth early/late over the whole clip) is not a reason to redo: `mv-edit/scripts/measure-lipsync-offset.py` measures each clip and the edit compensates
  by exactly the measurement (R5). Redo when the mouth sings the wrong words, is silent, or the method cannot read it but your eyes see an offset.

## Approvals

- **After triage:** you watch the flagged clips first, then the others at normal speed; fill in `qa/approvals.md`. Give the user: the table + the contact sheets.
- **Publish gate:** hand over `qa/publish-gate.md`; you score the human part + run the 5-person blind comparison. Never publish on your own.

## Say it right

| You might say | Term | Meaning |
|---|---|---|
| 12-frame sheet | contact sheet | evenly spaced frames of one clip for a quick look |
| grid showing through | storyboard grid leak | the clip shows the whole 2×2 sheet instead of the scene (~2 % of clips) |
| stuck picture | freeze | frame unchanged for ≥1 s |
| wrong person | identity drift | face/hair differs from the approved concept image |
| outfit changes colour | wardrobe drift | wardrobe not kept across the clip |
| blind test | blind pairwise test | watch two versions without knowing which is yours |
| gate | gate | fail it and you do not publish |
| lower bound | lower bound | the machine count can only be lower than the truth |

## Assumptions

- Templates A/B as in Workflow v1 §02 (A multi-scene, B one-take lyric video). The stage 0 scoring table §3.2 item D4
  names them the other way round (A = one take) — the skill follows Workflow v1.
- Stage 0 C3 says "grid leak in 5.4 % of clips"; the recipe book corrected it to ~2 % (MQ2-03).
- Blind-comparison reference MV for template A, MV #1: Novi `9zCLK3u9V70` (C1 4.2); download it when needed (optional, needs `yt-dlp`): `yt-dlp -f 'bv*[height<=1080]+ba/b' --merge-output-format mp4 -o qa/blind-compare/ref.mp4 'https://www.youtube.com/watch?v=9zCLK3u9V70'`.
- R1 colour measurement / R2 cut measurement (research scripts, copied into `scripts/measure-color.py`, `scripts/measure-cuts.py`) run with the repo venv `.venv/bin/python` (Windows `.venv/Scripts/python.exe`; installed from `requirements.txt`; override with the `MV_PY` variable); without it the gate says "not measured".
