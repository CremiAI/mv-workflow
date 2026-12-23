# How it works

Your coding agent is the director. There is no app, server or orchestrator program: the agent reads a skill (a Markdown
file) for each step, follows it, and calls small scripts where the result has to be exact.

| Part | Does | Where |
|---|---|---|
| **Skills** | tell the agent how to do each step, and when to stop for you | `.claude/skills/<name>/SKILL.md` |
| **Scripts** | beat grid, lyric timing, prompt assembly, cost caps, cuts, grade, export | `.claude/skills/<name>/scripts/` |
| **Recipe book** | the evidence behind the rules, by ID | `knowledge/recipe-book.md` |
| **Cremi CLI** | makes every image and clip | [`@cremi_ai/cli`](https://www.npmjs.com/package/@cremi_ai/cli) |
| **Your project** | one folder of plain files per MV | `mv/<slug>/` (never committed) |

## The steps

★ = the agent stops and you decide.

| # | Skill | Writes | You decide | Cost |
|---|---|---|---|---|
| 1 | [mv-song-analysis](../.claude/skills/mv-song-analysis/SKILL.md) | `song.json`, `music-timeline.md` | ★ listen to five lyric timings | free |
| 2 | [mv-concept](../.claude/skills/mv-concept/SKILL.md) | `concept/options.md` → `concept.md` | ★ pick one of three; approve the concept image | image |
| 3 | [mv-character-sheet](../.claude/skills/mv-character-sheet/SKILL.md) | `assets/assets.json`, character sheets | ★ faces, hair, ages | images |
| 4 | [mv-design-sheets](../.claude/skills/mv-design-sheets/SKILL.md) | wardrobe, location and prop sheets | ★ clothes, places, props | images |
| 5 | [mv-storyboard](../.claude/skills/mv-storyboard/SKILL.md) | `storyboard.json`, `storyboard.md` | ★ each chapter; the last step before most of the spending | free |
| 6 | [mv-image-prompt](../.claude/skills/mv-image-prompt/SKILL.md) | `prompts/image/`, `frames/` | ★ the scene images; clips follow them | images |
| 7 | [mv-video-prompt](../.claude/skills/mv-video-prompt/SKILL.md) | `prompts/video/jobs.jsonl` | the job table and quote | free |
| 8 | [mv-render-cremi](../.claude/skills/mv-render-cremi/SKILL.md) | `clips/`, `manifest.jsonl`, `spend-log.jsonl` | ★ the total quote, before rendering | video |
| 9 | [mv-clip-qa](../.claude/skills/mv-clip-qa/SKILL.md) | `qa/approvals.md`, `qa/redo.txt` | ★ keep, reject or redo each clip | redo only |
| 10 | [mv-edit](../.claude/skills/mv-edit/SKILL.md) | `edit/mv.mp4`, `edit/shorts/` | ★ rhythm, title card, which parts become Shorts | free |
| 11 | [mv-clip-qa](../.claude/skills/mv-clip-qa/SKILL.md) (gate) | `qa/publish-gate.md` | ★ publish or not | free |

Steps 3 and 4 can run side by side. Steps 8 and 9 repeat until every clip is a keeper. The project folder in full:
[project-folder.md](../.claude/skills/mv-make/references/project-folder.md).

You can stop at any point and come back days later. Ask "where is the MV at?" and the agent reads the folder, not its
memory.

**Shortcut.** For a vertical 9:16 clip of one character singing in a studio, `mv-short-studio` skips steps 1–5.

## The money gates

1. You give one credit cap per project. It is stored in `mv/<slug>/project.json`.
2. Images go through `cremi-spend.py`, clips through `cremi-submit.py`. Both read the live price or a free quote, add it
   to what the project has spent, and stop **before** calling Cremi when there is no cap (exit 3) or it would be passed
   (exit 4).
3. In Claude Code and Codex a hook also blocks `cremi image` and `cremi video` typed directly.
4. Every charge and refund is written to `spend-log.jsonl`.

The tests for this use a fake `cremi`, so running them costs nothing: `python3 -m unittest discover -s tests`.
Cremi's own daily limit still applies on top.

## Where the MV came from

`project.json` records the branch, version and commit of the workflow that made it, and exported files carry the same in
their metadata. Read it back with `project.py source <file.mp4>`, and quote it when you report a problem.

## Repository layout

```
.claude/skills/   13 skills: SKILL.md + references/ + scripts/
.claude/hooks/    money hook (Claude Code and Codex)
.agents/skills/   pointer skills for Codex and other agents (generated)
.codex/           Codex project settings: sandbox network, money hook
knowledge/        the recipe book behind the rules
packages/         optional packages, enabled one by one
examples/         a sample project for the free steps
scripts/          doctor, update, packages, checks, release
tests/            unittest suite (fake cremi, 0 credits)
docs/             these pages; media/ holds the README pictures
mv/               your projects (git-ignored)
```
