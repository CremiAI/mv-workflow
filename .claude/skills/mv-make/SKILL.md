---
name: mv-make
description: Use only when working in the cremi-mv-workflow repo (Cremi MV workflow, projects in mv/<slug>/). Orchestrates an AI music video from a song to a publishable file — calls mv-song-analysis → mv-concept → mv-character-sheet / mv-design-sheets → mv-storyboard → mv-image-prompt → mv-video-prompt → mv-render-cremi → mv-clip-qa → mv-edit → publish gate in order, keeps the project folder mv/<slug>/, one credit cap for the whole project, and stops exactly where a person must approve. Use when the user says "make a music video", "make an MV from this song", "make the MV end to end", "continue the MV", "where is the MV at", "MV status".
---

# mv-make — an MV from A to Z (thin orchestrator)

> **Repo check first.** This skill works only in a clone of
> [cremi-mv-workflow](https://github.com/CremiAI/mv-workflow), with commands run from the repo root: it calls
> the repo's scripts by path, and its paid steps rely on the repo's credit cap and money hook. If
> `.claude/skills/mv-make/scripts/cremi-spend.py` is not under the current folder: when the repo was just cloned, `cd`
> into it; otherwise stop and tell the user to clone the repo and open Claude Code or Codex in it (README → Install). Never run
> this skill's commands from a copy installed anywhere else.

This skill holds no rules for the individual steps: each step calls its own skill and follows that skill's rules. Rules
are only followed when they are part of each step's work package (SP-16) ⇒ before every step, open that skill's
SKILL.md; do not work from memory.

## Example

```text
Make an MV from this song: ~/Music/my-song.mp3
```

Creates `mv/my-song/`, asks one round of questions (template, concept direction, credit cap), then runs step 1 and
stops at the first ★. Later, "where is the MV at?" runs `project.py status mv/my-song` and continues from "Next step".

## Session start — ask ONE round of questions

1. `python3 -I .claude/skills/mv-make/scripts/project.py status mv/<slug>` — if the project exists, continue from
   "Next step". If not: `project.py create mv/<slug> --song <audio file> [--template A]`, then write `brief.md` (format
   in mv-concept).
2. Gather every question in one round: template A/B, concept/channel, **credit cap for the whole project**, LLM
   budget, permission to publish. Once the user answers the cap ⇒ `project.py cap mv/<slug> <credit> --note "<who
   approved, when>"`.
   **The cap has teeth:** every paid `cremi image|video` command goes through `scripts/cremi-spend.py` (images, sheets,
   concept) or `mv-render-cremi/scripts/cremi-submit.py` (clips). No `credit_cap` in `project.json` ⇒ both scripts exit
   ≠ 0 before the paid command; the hook `.claude/hooks/block-uncapped-cremi.py` blocks commands typed directly
   (Claude Code; Codex once the folder is trusted and the hook approved). Tests: `tests/`.
3. Midway, only ask when: a result contradicts something the user already approved (as a question with a default —
   PD-20), spending would go over the cap, or an action cannot be undone. Otherwise decide on your own (the option
   that covers the most, within the cap) and list the decision in your report.

## Steps

| # | Skill | Output (in `mv/<slug>/`) | ★ Person approves (stop here) | Money |
|---|---|---|---|---|
| 1 | mv-song-analysis | `song.json`, `music-timeline.md` | ear-check 5 lyric timing lines | $0 |
| 2 | mv-concept | `concept/options.md` → `concept.md` | **pick 1 of 3**, edit the motifs; approve the concept image (the source of truth for looks, RS2-22) | LLM; images at the live `cremi tools` price |
| 3–4 | mv-character-sheet + mv-design-sheets (in parallel) | `assets/assets.json` + images | **faces, hats, clothes, pets, props** — next to the concept image (RS2-29) | images at the live `cremi tools` price |
| 5 | mv-storyboard | `storyboard.json/.md`, `storyboard-check.md` | **review each chapter**: motifs in every state, locations, singing scenes — the last step that costs nothing | LLM |
| 6 | mv-image-prompt | `scenes[].image`, `frames/` | **approve the scene images** — clips follow the images, not the words (STD-35) | images at the live `cremi tools` price |
| 7 | mv-video-prompt | `scenes[].video`, `prompts/video/jobs.jsonl` | job table + one sample prompt per model | $0 (+`--quote`) |
| 8 | mv-render-cremi | `clips/`, `manifest.jsonl`, `spend-log.jsonl` | **quote total** before rendering | per quote |
| 9 | mv-clip-qa (triage) | `qa/approvals.md`, `qa/redo.txt` | **drop / redo** (mouth, hands, clothes/pet changing color) → back to 8 | redo ~+20 % (MQ1-32) |
| 10 | mv-edit | `edit/mv.mp4`, `edit/shorts/` | **cut rhythm, title card, Shorts segment** | $0 |
| 11 | mv-lyrics-overlay (planned) | lyric text for template B | ear-check, stressed words | $0 |
| 12 | mv-clip-qa (gate) | `qa/publish-gate.md`, `qa/blind-compare/` | **6 gates + 10 items + blind comparison with 5 people** — fail one gate ⇒ do not publish | $0 |

Real dependency order: 1 → 2 → (3, 4 in parallel) → 5 → (6, 7) → 8 ⇄ 9 → 10 → (11) → 12.
Director draft (optional): at step 5 mv-storyboard reviews and fixes a Cremi Studio Director draft against the recipe
book when there is one; without it the skill writes the board itself.

## Getting the MV over the line

- After every step run `project.py status` — it prints the next step, where it waits for a person, credits spent / cap,
  and the workflow branch + version (warns when the branch differs from the one the project was created on; appends a
  `workflow_log` line when the source changed). Where an mp4 came from: `project.py source <file.mp4>`.
- Once every clip is in ⇒ assemble and export ONE version RIGHT AWAY (even with clips you still want to redo), then
  optimize: more than half of the projects that paid for renders never exported (MQ1-30). The opening of the render
  should stand on its own (~24–40 s around the chorus — RS2-09).
- Broken clip: fix it at the image/storyboard level before re-rendering the video (88 % of redo money is video —
  MQ1-32).
- "In the code" ≠ "running" (MQ2-41): check that the previous step's output files really exist; do not trust a
  remembered state.
- Conflict between what a script detected and what the user approved: the user wins, but raise it as a question with a
  default (PD-20).
- Every change you want to call "better" needs a measurement, not just the fact that it was done (SP-01).

## For the person approving — summary

Session start: credit cap + template + channel concept. Then the 7 ★ stops in the table above. At every stop give:
the files to look at (absolute paths), a short table, a default recommendation. Overnight (20:00–07:00) do not wait:
take the recommendation, except spending over the cap (do not spend) and actions that cannot be undone (do not do
them).

## Naming

| You may say | Term | Meaning |
|---|---|---|
| MV folder | project folder `mv/<slug>/` | every file of one MV, names fixed across skills ([references/project-folder.md](references/project-folder.md)) |
| template A / B | template A (cinematic, many scenes) · B (lyric video, one camera move) | `project.py create --template A\|B` |
| cap | credit cap (`credit_cap`) | the most credits the whole project may spend |
| spend log | `spend-log.jsonl` | every credit charged / refunded |
| gate | gate | a stop you must pass before going on |
| Director draft | Director draft | a storyboard written by the Cremi Studio Director, reviewed by mv-storyboard |
| delivery file | delivery file | `edit/mv.mp4` |

## Defaults (open decisions)

- Render: every clip goes through the cremi CLI. Cap: none until the user sets one — ask once; no cap, no spending.
- Concept and storyboard: Claude writes the drafts and the skills check them; a Director storyboard draft is optional.
- Follow the settled rules (the settled-conflicts table), not whatever the code currently does.
- The numbers (count of locations, singing ratio, prop cap…) are estimates; the story decides.
- mv-lyrics-overlay does not exist yet (planned): template A only needs a title card — make it by hand per
  mv-edit/NG3-10.
