# Cremi MV workflow — instructions for agents (Claude Code, Codex, and others)

This repo turns one song into an AI music video (MV). The skills live in `.claude/skills/<name>/` and **only apply while
you work inside this repo**. Before each step, read `.claude/skills/<name>/SKILL.md` for that step (plus the
`references/` files it points to) and follow it, not memory. Every image and video is made with the **Cremi CLI**
(`cremi`, npm package `@cremi_ai/cli`): when it is missing or not logged in, set it up first (`mv-setup`).

## Which agent loads what

| Agent | Skills | Money hook | Network for `cremi` |
|---|---|---|---|
| Claude Code (CLI, Desktop → Code) | `.claude/skills/` | `.claude/settings.json` → `.claude/hooks/block-uncapped-cremi.py` | yes |
| Codex (CLI, IDE, app) | `.agents/skills/` — pointer skills that send you to `.claude/skills/<name>/SKILL.md` | `.codex/hooks.json` → the same hook script, once the folder is trusted and the hook approved in `/hooks` | `.codex/config.toml` (`network_access = true`), loaded once the folder is trusted |
| Cursor, Gemini CLI, GitHub Copilot, OpenCode | `.agents/skills/` (per their docs; not tested here) | none: rule 2 below is the only guard | depends on the tool |

The pointer skills are generated: after adding, renaming or re-describing a skill run
`python3 -I scripts/sync-agent-skills.py` (a test fails when they drift).

**Codex: you run the commands, paid ones included.** Once the user has approved the cap (and, for clips, seen the
quote), run the gated image commands and `cremi-submit.py submit / poll` yourself and report the results — do not hand
the commands to the user. Commands that write outside the repo (`npm install -g`, `brew`, `cremi login`) need the
user's approval to leave the sandbox, or the user runs them in a terminal.

Run every command from the **repo root**. A user's MV project lives in `mv/<slug>/` (never committed). Scripts are
called by path, `.claude/skills/<name>/scripts/…`; heavy Python (librosa, torch, OpenCV) runs with the repo's
`.venv/bin/python` (Windows: `.venv/Scripts/python.exe`). On Windows, Claude Code runs commands in Git Bash, so the
commands in SKILL.md work unchanged; PowerShell notes and known gaps: `docs/windows.md`.

## Skills — when to use which

| Skill | Use when | Step |
|---|---|---|
| `mv-setup` | "set up my machine", "check my machine", a tool is missing, not logged in to cremi | 0 |
| `mv-make` | "make an MV from this song: <audio file>", "continue the MV", "where is the MV at" — **orchestrator, start here** | A→Z |
| `mv-song-analysis` | analyse the song: BPM, sections, per-word lyric timing → `song.json` | 1 |
| `mv-concept` | 3 concepts of different kinds → pick 1 → `concept.md` (+ 3×3 concept image, costs credits) | 2 |
| `mv-character-sheet` | characters, identity lock, character sheet (costs credits) | 3 |
| `mv-design-sheets` | wardrobe / location / props sheets (costs credits) | 4 |
| `mv-storyboard` | storyboard + shot list `storyboard.json/.md` | 5 |
| `mv-image-prompt` | scene image / first-last frame prompts, image commands (costs credits) | 6 |
| `mv-video-prompt` | per-model video prompts, `prompts/video/jobs.jsonl`, `--quote` estimate (0 credits) | 7 |
| `mv-render-cremi` | submit clips through cremi (costs credits), poll, download, chain clips | 8 |
| `mv-clip-qa` | clip triage, contact sheets, publish gate, blind comparison | 9 |
| `mv-edit` | edit, cuts, transitions, grade (LUT), export | 10 |
| `mv-short-studio` | **vertical 9:16 studio short**: a character lip-syncs in a studio, ≤15 s slices, multi-model quote, assemble — shortcut path, no song analysis needed | shortcut |

## Optional packages (`packages/`)

Workflows not everyone needs live in `packages/<package>/`, NOT in `.claude/skills/`, so they do not load for people
who have not enabled them: `sketch-to-video` (split-screen storyboard ↔ final reel), `lyric-music-video` (lyric video
for an AI idol), `dance-to-video` (dance MV from real choreography). Users enable them: `python3 -I scripts/packages.py enable <package>`
(remove: `disable`; list: `list`); enabling also writes its pointer in `.agents/skills/<package>` for Codex. A package
that is not enabled: when the user asks for its job, read `packages/<package>/SKILL.md`.
Enable a package only when the user asks. Modules shared between packages: `packages/_shared/`. Adding a package ⇒
add `/.claude/skills/<package>` and `/.agents/skills/<package>` lines to `.gitignore`.

## Money rules (hard)

1. One credit cap per project: `mv/<slug>/project.json` → `credit_cap`. Ask the user **once** before the first paid
   step, then record it with `python3 -I .claude/skills/mv-make/scripts/project.py cap mv/<slug> <credits> --note "…"`.
2. **Never type `cremi image` / `cremi video` / `cremi run generate_*` directly.** Paid commands go through:
   - images, sheets, concepts: `cd mv/<slug> && python3 -I ../../.claude/skills/mv-make/scripts/cremi-spend.py . -- cremi image …`
   - clips: `python3 -I .claude/skills/mv-render-cremi/scripts/cremi-submit.py submit mv/<slug> --yes`
   Both scripts exit non-zero **before** the paid command when there is no cap (3) or it would go over the cap (4).
   Claude Code and Codex (trusted folder, approved hook) run a hook that blocks directly typed commands; in any other
   agent — or Codex before the hook is approved — this rule is the only guard, keep it.
3. Free, run as needed: `--quote`, `--help`, `cremi tools`, `cremi models`, `cremi --json run list_video_models`,
   `cremi upload`.
4. Mid-way, only stop to ask when: something contradicts what the user approved, spend would exceed the cap, or the
   action cannot be undone.

## Knowledge

- `knowledge/recipe-book.md` (+ `.jsonl`): the "recipe book" — what was A/B-tested, measured or decided, with evidence.
  Skills cite its rule IDs (`MQ1-16`, `NG4-06`, `SP-13`, `DEC-05`, …): look an ID up before changing the rule it backs.
  The `.md` is generated: edit the `.jsonl`, then run `python3 -I scripts/build-recipe-book.py`.
- `knowledge/internal/` (private repo only, never published): rows about the Cremi product's internals. Some skills
  cite those IDs; in the public edition they are simply absent.
- CLI documentation: `npm view @cremi_ai/cli`, `cremi --help`, `cremi models` and https://cremi.ai/llms.txt — do not
  copy it into the repo. The CLI is what users pay for with credits (generation, upload, login, agent hookup); its only
  source of truth is the `@cremi_ai/cli` package + llms.txt. The workflow (rules, prompts for concept and storyboard)
  belongs to this repo. Scripts that need prices read them live at run time (`scripts/_live_prices.py`, 0 credits).

## Conventions

- In the skills, "you" is the person making the MV.
- Never write to `~/.claude`, `~/.codex` or other global config. Never print cremi tokens.
- Changing a skill ⇒ bump `VERSION` and add a `CHANGELOG.md` entry. Tests: `python3 -m unittest discover -s tests`.
- Inside this repo its own skills come first. A global copy (`cremi-mv-*`, from `install-global.py`) or Cremi's general
  `cremi` skill (from `cremi skill install`) may load too: for an MV use `mv-make` and the money gates above, not them.
- Releases: [docs/releasing.md](docs/releasing.md). A release must pass `python3 -I scripts/check-published.py --ref
  <branch>`.
- Model table out of date vs Cremi? `python3 scripts/check-model-table.py` (0 credits).
- Projects made before 0.15.0 (Vietnamese file names such as `du-an.json`): `python3 -I scripts/migrate-project.py
  mv/<slug>` — the money gates also do this automatically.
