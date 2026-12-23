# Project folder `mv/<slug>/` — who writes, who reads

Read from each skill's SKILL.md on 2026-11-25. Each skill writes only its own part; three skills write
`storyboard.json`, each its own section.

| File / folder | Written by | Read by |
|---|---|---|
| `project.json` | mv-make (`project.py create/cap/status`), mv-edit (export appends a log entry) | every paid step: `credit_cap`, `template`, `mv_type` · provenance: `workflow {branch, version, commit, dirty}` at creation, `workflow_log[]` (+ `at`, `step`) |
| `brief.md` | you / Claude copying your words | mv-concept (MV type, background, `## Idea (English)`, hard requirements) |
| `audio/<slug>.mp3` · `lyrics.txt` | you | mv-song-analysis · mv-edit (sound) · mv-clip-qa (gate) |
| `song.json` (`mv-song/1`, `duration_ms`, `downbeats_ms`, `sections`, `lyric_lines`) · `music-timeline.md` · `song/` | mv-song-analysis | concept, storyboard, edit |
| `concept/options.md` · `concept.md` · `concept/review.md` · `concept/opt<N>.png` | mv-concept | sheets, storyboard, image-prompt |
| `assets/assets.json` (+ sheet images) | mv-character-sheet, mv-design-sheets | storyboard, image-prompt, video-prompt |
| `storyboard.json` (header + scenes) · `storyboard.md` · `storyboard-check.md` | mv-storyboard | every later step |
| `storyboard.json` → `scenes[].image` · `prompts/image/*.txt` · `prompts/image/jobs.jsonl` · `frames/<id>.png` | mv-image-prompt | video-prompt, render |
| `storyboard.json` → `scenes[].video` · `prompts/video/<id>.<model>.txt` · `prompts/video/jobs.jsonl` | mv-video-prompt | mv-render-cremi |
| `manifest.jsonl` · `spend-log.jsonl` | mv-render-cremi (clips), mv-character-sheet / mv-design-sheets (sheets) | mv-make (money), clip-qa, edit |
| `clips/<id>.mp4` · `clips/<id>-last.png` · `frames/chain/<id>-cut.png` | mv-render-cremi | clip-qa, edit |
| `qa/clip-qa.jsonl` · `qa/sheets/` · `qa/approvals.md` · `qa/redo.txt` | mv-clip-qa (triage) | render (redo), edit |
| `edit/edl.json` (+ `workflow` block of the last export) · `edit/assembled.mp4` · `edit/grade.mp4` · `edit/mv.mp4` · `edit/shorts/` | mv-edit | clip-qa (gate), lyrics-overlay |
| `qa/publish-gate.md` · `qa/color.json` · `qa/cuts.json` · `qa/blind-compare/` | mv-clip-qa (gate) | you decide whether to publish |
| `lyrics/` (`.ass`, `positions.json`) — planned names, the skill does not exist yet | mv-lyrics-overlay (planned) | edit (burns the text in before export) |

Project folders made before 0.15.0 (`du-an.json`, `so-chi.jsonl`, Vietnamese keys) are upgraded in place, once, the
first time `project.py`, `cremi-spend.py` or `cremi-submit.py` touches them
(`scripts/migrate-project.py` does it by hand).

## Money

- One cap for the whole project: `project.json` `credit_cap`. Ask the user ONCE before the first paid step (usually the
  concept images in mv-concept); changing the cap with `project.py cap` records the history (`cap_history`).
- Every credit charge goes to `spend-log.jsonl` (`credit` positive, refunds negative). Images: the CLI has no
  `--quote` ⇒ logged at the live list price from `cremi tools` (the `cremi-spend.py` gate reads it at run time; the repo
  keeps no price table). Video: per `--quote` / `Credits charged`.
- LLM spend (drafts, ai-multimodal) does not count toward credits: it has its own LLM budget (default
  ≤ $5/day).

## Estimate for a 34-scene, 4:00 MV (example)

| Part | Path | Credits | ≈ $ |
|---|---|---|---|
| 3 concept images + 3 characters + 6–8 design sheets | cremi image gpt-image-2 2K | ~170–280 | 2–4.5 |
| 34 frames / scene images | cremi image | 450–480 | 6–8 |
| 34 clips | minimax-h3 720p through the CLI | ~1,250 (+20 % redo) | 16–24 |
| post-production, QA | local ffmpeg | 0 | 0 |

Whole workflow: 7–10 person-hours, about $25–36 in credits, plus $3–6 of LLM.
