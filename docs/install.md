# Install, update, remove

The one-line install is in the [README](../README.md#install). This page is the detail behind it.

## Requirements

- **A Cremi account and the Cremi CLI** (`@cremi_ai/cli` ≥ 0.8). It makes every image and video, and those cost Cremi
  credits.
- **Claude Code or Codex.** Other agents that read `.agents/skills/` should work but are not tested.
- **Python ≥ 3.10** (`python3`), **ffmpeg**, **Node ≥ 18** (for the CLI), and Git Bash on Windows.
- **For song analysis:** the packages in `requirements.txt` (torch is ~2 GB), `whisper-cli` (whisper.cpp) and the
  models, ~5 GB in total. Their `.venv` needs Python 3.10–3.13; `doctor.py --install` picks one, or installs Python 3.13
  next to a newer `python3`.

## Installer options

Put them after `bash -s --`, for example `… | bash -s -- --minimal`.

| Option | Effect |
|---|---|
| `--dir <folder>` | install somewhere other than `~/cremi-mv-workflow` |
| `--minimal` | skip the ~5 GB song-analysis packages; the vertical studio short still works |
| `--no-login` | do not open the browser to sign in to Cremi |

The installer never spends credits and never writes to `~/.claude` or `~/.codex`. Run it again at any time to update.

## By hand

```bash
npm install -g @cremi_ai/cli@0.8     # macOS also: curl -fsSL https://cremi.ai/install.sh | sh
cremi login                          # opens the browser: sign in, click Allow (no token to copy)
cremi doctor                         # should say "Connected : yes"

git clone https://github.com/CremiAI/mv-workflow cremi-mv-workflow && cd cremi-mv-workflow
python3 scripts/doctor.py                   # lists what is missing, with install commands for macOS and Windows
python3 scripts/doctor.py --install --yes   # installs it (asks nothing more)
```

The Python environment alone: `python3.13 -m venv .venv && .venv/bin/python -m pip install -r requirements.txt`
(Windows: `py -3.13 -m venv .venv`, then `.venv\Scripts\python.exe`). `scripts/doctor.sh` and `scripts\doctor.ps1` are
thin wrappers around `doctor.py`.

## Open your agent in the repo

Skills only load when the session starts in the repo folder.

- **Claude Code:** `cd cremi-mv-workflow && claude`, or a new Code tab in Claude Desktop on that folder.
- **Codex:** `cd cremi-mv-workflow && codex`, answer **yes** when Codex asks to trust the folder, then type `/hooks` and
  approve the money hook. Trusting loads `.codex/config.toml`, which gives Codex's sandbox the network the Cremi CLI
  needs, and `.codex/hooks.json`. Commands that write outside the repo (`npm install -g`, `brew`, `cremi login`) ask for
  your approval.

**Clone is the only supported install.** The skills call the repo's scripts by path, and the money hook only exists in
a session opened in the clone, so a skill folder copied elsewhere (`npx skills add`, a plugin, a global copy) cannot
work on its own: every skill starts with a repo check and stops outside a clone. A Claude Code plugin is planned.

This repo never runs `cremi mcp install` or `cremi skill install`: those write global config (`~/.claude`,
`~/.codex`, `~/.cursor`). If you already installed Cremi's general `cremi` skill, it may load here too; inside this
repo the `mv-*` skills and their money gates take precedence (see [AGENTS.md](../AGENTS.md)).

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

## Removing it

Your projects live in `mv/` inside the repo folder: copy out what you want to keep, then delete the folder. The Cremi CLI
is separate (`npm uninstall -g @cremi_ai/cli`).
