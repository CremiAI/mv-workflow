# Cremi MV workflow

[![CI](https://github.com/CremiAI/mv-workflow/actions/workflows/check.yml/badge.svg)](https://github.com/CremiAI/mv-workflow/actions/workflows/check.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Release](https://img.shields.io/github/v/release/CremiAI/mv-workflow?sort=semver)](https://github.com/CremiAI/mv-workflow/releases)

**Turn one song into an AI music video, with your coding agent — Claude Code or Codex — doing the work and you
approving each step. Every image and video is made with the [Cremi](https://cremi.ai) CLI.**

<!-- DEMO: before launch, put a 30–60 s cut of an MV made with this workflow here (song and characters owned by
Cremi AI, e.g. The Velvetones): a poster image linking to the video. -->

A set of agent skills (the open `SKILL.md` format) that walk an agent through making an MV with the
[Cremi](https://cremi.ai) CLI:

song analysis → concept → character and design sheets → storyboard → image and video prompts → render → clip QA →
edit → publish gate.

Each step is a skill in `.claude/skills/` (Codex and other agents reach it through pointer skills in `.agents/skills/`):
a `SKILL.md` the agent follows, reference notes, and small Python scripts
for the deterministic parts (beat grid, lyric timing, prompt assembly, cost caps, cuts, grading, export). The rules in
the skills cite rows of [`knowledge/recipe-book.md`](knowledge/recipe-book.md), our record of what was A/B-tested and
measured. Image and video generation go through the `cremi` CLI and **cost Cremi credits**; everything else runs
locally for free.

Status: used on macOS. Windows support is written and partly covered by CI (see [docs/windows.md](docs/windows.md));
not every skill has been run end to end on a Windows machine. Version: [`VERSION`](VERSION), changes:
[`CHANGELOG.md`](CHANGELOG.md).

## Works with

| Agent | Status | Skills from | Money hook |
|---|---|---|---|
| [Claude Code](https://claude.com/claude-code) (CLI, or Claude Desktop → Code tab) | used daily | `.claude/skills/` | `.claude/settings.json` |
| [Codex](https://developers.openai.com/codex) (CLI, IDE extension, app) | tested with Codex CLI 0.179 | `.agents/skills/` | `.codex/hooks.json` (trust the folder, approve in `/hooks`) |
| Cursor, Gemini CLI, GitHub Copilot, OpenCode | should work, not tested | `.agents/skills/` (per their docs) | none — the money gates still stop paid commands without a cap |

Whichever agent you use, open it **in this repo** (skills only load when the session starts in the repo folder).

## Requirements

- **A Cremi account and the Cremi CLI** (`@cremi_ai/cli` ≥ 0.8): it generates every image and video, and paid steps
  cost Cremi credits. Install it first — [Install → 1](#1-the-cremi-cli-it-makes-every-image-and-video).
- Claude Code or Codex (see [Works with](#works-with)).
- Python ≥ 3.10 (`python3`), ffmpeg, Node ≥ 18 (for the CLI); Git Bash on Windows. The song-analysis `.venv` needs
  Python 3.10–3.13: `doctor.py --install` picks one, or installs Python 3.13 next to a newer `python3`.
- For song analysis: the Python packages in `requirements.txt` (torch is ~2 GB) and `whisper-cli` (whisper.cpp).

## Install

**One line.** macOS (Terminal):

```bash
curl -fsSL https://raw.githubusercontent.com/CremiAI/mv-workflow/main/install.sh | bash
```

Windows (PowerShell):

```powershell
irm https://raw.githubusercontent.com/CremiAI/mv-workflow/main/install.ps1 | iex
```

It downloads the repo to `~/cremi-mv-workflow`, installs what is missing (the Cremi CLI, ffmpeg, the Python `.venv` and
the song-analysis models, ~5 GB), opens the browser so you can sign in to Cremi (click **Allow**), and prints what to
say to Claude Code or Codex. Measured on fresh machines: 2–6 minutes, depending on your connection. Run it again at any
time to update. `… | bash -s -- --minimal` skips the 5 GB of song-analysis packages (the studio-short path still
works). It never spends credits and never writes to `~/.claude` or `~/.codex`. Read it first if you like:
[`install.sh`](install.sh), [`install.ps1`](install.ps1). The steps below do the same by hand.

### 1. The Cremi CLI (it makes every image and video)

```bash
npm install -g @cremi_ai/cli@0.8     # Node ≥ 18 · macOS also: curl -fsSL https://cremi.ai/install.sh | sh
cremi login                          # opens the browser: sign in to Cremi, click Allow (no token to copy)
cremi doctor                         # should say "Connected : yes"
```

Same commands in PowerShell on Windows. Prices are read live from Cremi (`cremi tools`, and `--quote` on a video,
both free), so every paid step shows its number before it runs. The agent can also do this step for you (below), but
everything else depends on it.

### 2. The repo and the rest of the machine

**One prompt.** Paste this into Claude Code or Codex opened in any folder:

```text
Clone https://github.com/CremiAI/mv-workflow into a folder named cremi-mv-workflow, open it, read .claude/skills/mv-setup/SKILL.md in it and set up my machine exactly as that file says.
```

The agent clones the repo, runs the machine check, shows what is missing, asks you **once**, installs it (Cremi CLI,
ffmpeg, Python `.venv`, the song-analysis models) and signs you in to Cremi through the browser (you only click
**Allow**; no token is copied into the chat). In Codex, commands that write outside the repo (`npm install -g`,
`brew`, `cremi login`) ask for your approval first. If you already opened the repo, just say "set up my machine".

**By hand.**

```bash
git clone https://github.com/CremiAI/mv-workflow cremi-mv-workflow && cd cremi-mv-workflow
python3 scripts/doctor.py               # lists what is missing, with install commands for macOS and Windows
python3 scripts/doctor.py --install --yes   # installs it (asks nothing more)
```

### 3. Open your agent in the repo

- **Claude Code:** `cd cremi-mv-workflow && claude` (or a new Code tab in Claude Desktop on that folder).
- **Codex:** `cd cremi-mv-workflow && codex`, answer **yes** when Codex asks to trust the folder, then type `/hooks`
  and approve the money hook. Trusting loads `.codex/config.toml`, which gives Codex's sandbox the network the Cremi
  CLI needs (without it every `cremi` command fails inside Codex), and `.codex/hooks.json`.

Manual venv (Python 3.10–3.13): `python3.13 -m venv .venv && .venv/bin/python -m pip install -r requirements.txt`
(Windows: `py -3.13 -m venv .venv`, then `.venv\Scripts\python.exe`). `scripts/doctor.sh` and `scripts\doctor.ps1`
are thin wrappers around `doctor.py`.

**Clone is the only supported install.** The skills call the repo's scripts by path, and the money hook only exists in
a session opened in the clone, so a skill folder copied elsewhere (`npx skills add`, a plugin, a global copy) cannot
work on its own: every skill starts with a repo check and stops outside a clone. A Claude Code plugin is planned.

This repo never runs `cremi mcp install` or `cremi skill install`: those write global config (`~/.claude`,
`~/.codex`, `~/.cursor`). If you already installed Cremi's general `cremi` skill, it may load here too; inside this
repo the `mv-*` skills and their money gates take precedence (see [AGENTS.md](AGENTS.md)).

## Quick start

Open Claude Code or Codex at the repo root and say:

```text
Make an MV from this song: <path to the audio file>
```

The `mv-make` skill asks one round of questions (template, concept direction, credit cap…), then goes step by step
and stops where a human has to approve. Projects live in `mv/<slug>/` and are never committed. Once you approve the
cap and the quote, the agent runs the image and video generation itself (Cremi CLI, through the money gates),
downloads the clips and shows them to you — in Codex too.

Shorter path — a vertical 9:16 "studio" short where a character lip-syncs (no song analysis needed; check the machine
with `python3 scripts/doctor.py --minimal`):

```text
Make a studio short from this song: <audio file>. Section 0:54–1:24. Character: a woman in her twenties,
shoulder-length hair, denim jacket. Quote first, generate nothing yet.
```

To try the free steps without a song of your own, see [`examples/`](examples/README.md).

## Credits and the money cap

- One credit cap per project: `mv/<slug>/project.json` → `credit_cap`. The agent asks you **once**, before the first
  paid step.
- Paid commands only run through two gates: `.claude/skills/mv-make/scripts/cremi-spend.py` (images, sheets) and
  `.claude/skills/mv-render-cremi/scripts/cremi-submit.py` (clips). No cap ⇒ they stop before spending (exit 3);
  over the cap ⇒ they stop (exit 4). Claude Code and Codex also run a hook that blocks `cremi image|video` typed directly. The
  optional `lyric-music-video` package checks the same kind of cap in its own scripts.
- What it costs: the repo keeps no price table. Video prices come from a free quote (`cremi video … --quote`) and image
  prices are read live from `cremi tools`, so every paid step shows its number before it runs. One measured example:
  a 3-minute lyric video (16 shots) took about 450–700 credits for the first cut
  ([lyric-music-video](packages/lyric-music-video/SKILL.md#models-and-costs-cremi)).
- Cremi's own server-side daily limit still applies on top.

Proof: `python3 -m unittest discover -s tests` (the `cremi` used by the tests is a fake; 0 credits).

## Privacy and network

This repo has **no telemetry**: none of its code reports usage, errors or analytics anywhere. Your songs, lyrics and
projects stay in `mv/<slug>/` on your machine, except what you send to Cremi to generate. Network traffic comes only
from the tools it runs:

| When | Goes to | What is sent |
|---|---|---|
| `cremi login` | cremi.ai (`/api/cli/auth/start`) | your computer's host name, to label the sign-in request you approve in the browser. The token that comes back is stored in `~/.config/cremi/config.json` |
| every `cremi` command (images, clips, quotes, model lists, `cremi upload`) | cremi.ai, the Cremi MCP endpoint (`/mcp-server/http`) | your Cremi token, the CLI name and version, and the command's input: prompts, model and settings, and the files you upload (reference images, frames, song sections for lip-sync) |
| a finished image or clip | the media URL Cremi returns | a plain download |
| `scripts/doctor.py` | registry.npmjs.org (latest CLI version), huggingface.co (the whisper.cpp model, once), cremi.ai/install.sh (only when you agree to install the CLI) | nothing about you |
| first song analysis | PyTorch Hub / Hugging Face model downloads | nothing about you |
| optional, only if you set it up | packages: Codex CLI → ChatGPT (lyric-music-video: the song brief for concepts and fonts, and the keyframe contact sheet for a critique, with your own ChatGPT login), Mixkit / Wikimedia downloads and model files from GitHub, Google Storage and Hugging Face (dance-to-video) | what that tool needs |

The `cremi` CLI is a separate MIT-licensed package (`npm view @cremi_ai/cli`); `--server` / `CREMI_SERVER_URL` point it
at another server. What Cremi does with uploads is covered by Cremi's [Terms of Service](https://cremi.ai/tos) and
[Privacy Policy](https://cremi.ai/privacy-policy).

## Commands

Everything is driven by chat; these are the scripts the skills call, for reference.

| Command | What it does |
|---|---|
| `python3 scripts/doctor.py [--install --yes] [--minimal] [--login]` | machine check / install / browser login |
| `python3 scripts/update.py [--check]` | `git pull --ff-only`, then show the new CHANGELOG entries |
| `python3 -I scripts/packages.py list\|enable\|disable <package>` | optional packages (below) |
| `python3 scripts/install-global.py install\|list\|remove <skill>` | copy one skill to `~/.claude/skills` (opt-in) |
| `python3 -I scripts/migrate-project.py mv/<slug>` | upgrade a project made before 0.15.0 |
| `python3 -I .claude/skills/mv-make/scripts/project.py create\|cap\|status\|source …` | project folder, cap, progress, provenance of an exported file |
| `python3 -I .claude/skills/mv-make/scripts/cremi-spend.py <project> -- cremi image …` | money gate for images |
| `python3 -I .claude/skills/mv-render-cremi/scripts/cremi-submit.py quote\|submit\|poll\|total mv/<slug>` | money gate for clips |
| `python3 scripts/check-model-table.py` | compare the skill's model table with Cremi's live list (0 credits) |
| `python3 -I scripts/check-published.py [--ref <branch> \| <folder>]` | scan a branch or folder for credentials and internal references before publishing |
| `python3 -I scripts/lint-skills.py` | lint the skills (gate sentence, repo check, AGENTS.md index) |
| `python3 -I scripts/build-recipe-book.py [--check]` | regenerate `knowledge/recipe-book.md` from its JSONL |

## Optional packages (`packages/`)

Skills in `.claude/skills/` load for everyone who opens the repo. Packages load only after you enable them on your
machine:

```bash
python3 -I scripts/packages.py list
python3 -I scripts/packages.py enable sketch-to-video    # then start a new Claude Code session
python3 -I scripts/packages.py disable sketch-to-video
```

| Package | What it does |
|---|---|
| [sketch-to-video](packages/sketch-to-video/README.md) | vertical split-screen reel: pencil storyboard sheet ↔ final shot, cut on the beat |
| [lyric-music-video](packages/lyric-music-video/README.md) | lyric video for an AI idol: timed lyrics, beat-snapped cuts, per-idol asset library |
| [dance-to-video](packages/dance-to-video/README.md) | dance MV from real choreography: free-licence choreography library, anonymised depth/pose, previs, block-by-block generation |

## Updating

Say "update the workflow", or run `python3 scripts/update.py` (stops if you have uncommitted changes). Skills are read
straight from the repo, so pulling is all it takes.

Every MV records which copy of the workflow made it: `project.json` has `workflow: {branch, version, commit, dirty}`,
and exported files carry `comment = "cremi-mv-workflow <branch> <version> <commit>"` (read it back with
`project.py source <file.mp4>`). Quote it when you report a problem.

## Global install (opt-in, one skill at a time)

By default nothing is installed outside the repo. To make one skill visible to sessions opened elsewhere:
`python3 scripts/install-global.py install mv-storyboard` (→ `~/.claude/skills/cremi-mv-storyboard/`; `--agent codex`
for `~/.codex/skills`). A global copy does not update itself and has no money-cap hook; its commands still run from
the repo root, and inside the repo the repo's own skill takes precedence over the copy.

## Repository layout

```
.claude/skills/   13 skills (SKILL.md + references/ + scripts/)
.claude/hooks/    money-cap hook (used by Claude Code and Codex)
.agents/skills/   pointer skills for Codex and other agents (generated: scripts/sync-agent-skills.py)
.codex/           Codex project settings: sandbox network, money hook
knowledge/        the recipe book behind the rules (rule IDs cited by the skills)
packages/         optional packages + packages/_shared
examples/         a small sample project for the 0-credit steps
scripts/          doctor, update, packages, global install, migration, checks, release
tests/            unittest suite (stdlib only, fake cremi, 0 credits)
docs/             windows.md, known-issues.md, releasing.md
mv/               your projects (git-ignored)
```

## Contributing

Bug reports, fixes and new skills are welcome: see [CONTRIBUTING.md](CONTRIBUTING.md) (tests, the money rule for
tests, versioning) and the [Code of Conduct](CODE_OF_CONDUCT.md). Security problems: [SECURITY.md](SECURITY.md), not a
public issue.

```bash
python3 -m unittest discover -s tests          # full suite, 0 credits
python3 -I scripts/lint-skills.py              # skill lint
python3 -I -m compileall -q .claude scripts tests packages
```

## License

[MIT](LICENSE) © 2026 Cremi AI. Third-party files bundled here keep their own licences: see
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
