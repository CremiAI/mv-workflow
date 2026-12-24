---
name: mv-setup
description: Use only when working in the cremi-mv-workflow repo (Cremi MV workflow, projects in mv/<slug>/). Checks and sets up the machine (macOS or Windows) for the Cremi MV workflow on the user's behalf — cremi CLI ≥0.8 + browser login (`cremi login`, the user only clicks Allow), ffmpeg, Git Bash (Windows), python3 + the repo's .venv + the packages in requirements.txt, the song-analysis models — with scripts/doctor.py, asking ONCE before installing anything. Use when the user says "set it up for me", "set up the MV workflow", "check my machine", "what's missing", "install what's missing", "run doctor", "log in to cremi", "install the CLI", "clone … and set it up", or when an mv-* skill reports a missing tool.
---

# mv-setup — Claude installs, the user does not type commands

> **Repo check first.** This skill works only in a clone of
> [cremi-mv-workflow](https://github.com/CremiAI/mv-workflow), with commands run from the repo root: it calls
> the repo's scripts by path, and its paid steps rely on the repo's credit cap and money hook. If
> `.claude/skills/mv-make/scripts/cremi-spend.py` is not under the current folder: when the repo was just cloned, `cd`
> into it; otherwise stop and tell the user to clone the repo and open Claude Code or Codex in it (README → Install). Never run
> this skill's commands from a copy installed anywhere else.

The user may only chat (Claude Desktop -> Code tab, Claude Code, or Codex). The agent runs the commands; the user
answers "yes/no" **once** and clicks **Allow** on the Cremi page when logging in. There is no copy-a-token step. Never print,
read out, ask for, or write a token into any file of the repo.

**Session opened in another folder** (the user pasted the one-line prompt from the README: clone, then set up): this
skill may not be loaded yet — the agent reads this file directly (`<repo>/.claude/skills/mv-setup/SKILL.md`) and
follows it. Every command below runs **from the repo root**: type `cd <repo> && …` in each command. When setup is done
(step 5) tell the user to **open a new session in the repo folder**: the `mv-*` skills and the hook that blocks
credit-spending commands only load when the session starts inside the repo.
- Claude Code / Claude Desktop: a new Code tab in the repo folder (skills `.claude/skills/`, hook `.claude/settings.json`).
- Codex: `cd <repo> && codex`, answer **yes** when Codex asks to trust the folder (or run `codex --trust` once), then
  type `/hooks` and approve the money hook. Trusting loads `.codex/config.toml` (network for the Cremi CLI — without
  it every `cremi` command fails inside Codex's sandbox) and `.codex/hooks.json`; skills load from `.agents/skills/`.

**Codex sandbox.** Commands that write outside the repo — `npm install -g`, `brew`, `winget`, `cremi login` (it saves
the login under your home folder) — make Codex ask to run them outside its sandbox: tell the user what the command does
and let them approve. If they prefer, give them the one command to run in their own terminal instead
(`cremi login`, or `python3 scripts/doctor.py --install --yes`) and continue when they say it is done.

One script for both systems: `python3 scripts/doctor.py` (from the repo root). Installer: macOS => Homebrew; Windows =>
winget (Chocolatey when winget is missing). Windows without a working `python3` => run
`powershell -ExecutionPolicy Bypass -File scripts/doctor.ps1` (same flags; it looks for `py -3`/`python`, or prints how
to install one). Windows details and what is not yet tested on a real Windows machine: `docs/windows.md`.

## Example

```text
Set up my machine
```

Runs `python3 scripts/doctor.py`, shows what is missing, asks once, installs it with `--install --yes`, and opens the
browser for `cremi login`. Ends with the first thing to say: "Make an MV from this song: <file>". 0 credits.

## Steps

1. `python3 scripts/doctor.py --install`. Read the 3 groups: **Required** · **Step 1 song analysis** · **Optional**.
   Every missing line has an `install:` hint with the command for both Mac and Windows; the "Install plan" block lists
   the commands that WILL run on this machine.
   Doctor adds the install folders that really exist to the session's PATH (`/opt/homebrew/bin`; Windows: the PATH in
   the registry, `WinGet\Links`, `%APPDATA%\npm`) and prints them if it did — Claude Desktop's PATH can be shorter than
   the Terminal's.
   `.venv` is built with Python 3.10–3.13 only (the song-analysis packages have no wheels for newer versions; a
   Homebrew `python3` 3.15 broke the install on 2026-12-22). Doctor picks an installed 3.13 → 3.10; with none, the plan
   installs Python 3.13 first (uv, Homebrew `python@3.13` or winget) and leaves `python3` as it is. A `.venv` built
   with a newer Python is rebuilt.
2. Show the user the missing list + the "Install plan" block (estimated size: torch ~2 GB, whisper model ~3 GB,
   HDemucs + wav2vec2 ~1 GB) and ask **one question**: install everything / required only / nothing.
3. Yes => `python3 scripts/doctor.py --install --yes` (required only: add `--required-only`).
   - macOS without Homebrew => do not install brew yourself (it needs the machine password); give the link
     https://brew.sh, the user pastes one line into Terminal — the one place where typing a command is unavoidable.
   - Windows: winget may show a UAC prompt (Node, Git) => tell the user to click **Yes**. After installing => the user
     **quits Claude Desktop completely and reopens it** (the new PATH only applies to new processes), then run step 1
     again.
4. **Log in to cremi** (the "cremi not logged in" line). Needs cremi **≥0.8.0** — a machine without cremi, or with
   0.6–0.7 and not logged in, shows the cremi line as MISSING and it is part of the "Install plan" of steps 2–3:
   upgrade/install first, within that same single question, no extra question. A 0.6–0.7 machine **already logged in**:
   doctor lets it pass (it only reminds you to upgrade), no need to log in again.
   - How doctor installs cremi: **macOS** => Cremi's official path `curl -fsSL https://cremi.ai/install.sh | sh` (pinned
     to 0.8.x with `CREMI_CLI_PKG=@cremi_ai/cli@0.8`; when the npm prefix is not writable it installs into
     `~/.cremi/bin`, which doctor adds to PATH). Doctor runs it **without a TTY** => the script stops after installing
     the CLI: no automatic `cremi login`, no `cremi mcp install` / `cremi skill install`. install.sh fails => doctor
     falls back to `npm install -g @cremi_ai/cli@0.8`. **Windows** => `npm install -g @cremi_ai/cli@0.8` (install.sh is
     `sh`, not tested on Windows).
   Then:
   - Run `python3 scripts/doctor.py --login` **always in the background** (Claude Code: Bash `run_in_background:
     true`): the command can run for up to ~11 minutes, longer than the 10-minute cap of a foreground Bash call. A tool
     without background mode: `timeout` ≥ 900000 ms. Codex: the login writes outside the sandbox, so Codex asks for
     approval first; the simplest path is to ask the user to run `cremi login` in their own terminal, then check with
     `python3 scripts/doctor.py`. It calls `cremi login` (how the CLI logs in, the link, the code,
     the code lifetime: `cremi login --help` and https://cremi.ai/llms.txt — not copied into the repo).
   - Read the output after a few seconds. Seeing `WAITING FOR APPROVAL` => tell the user **right away**: check the code
     on the Cremi page matches the code in the output, then click **Allow** (sign in to Cremi first if needed). The
     browser did not open => give them the link printed in the output.
   - Wait for the command to finish. Doctor checks again with `cremi doctor`:
     `LOGGED IN` => done · `login did not finish` (denied / code expired) => ask whether the user is still there, run
     `--login` again **once**; fails again => stop, give them the command to run later (nobody answering: do not run
     it again) · `could not reach the Cremi server` => check the network, run again · `the Cremi site does not accept
     browser login yet` => stop, tell the user, **never** switch to asking for a token.
   - Fallback — **only when this machine cannot open a browser** (remote machine, headless session):
     `python3 scripts/doctor.py --login --no-browser`. The user opens the printed link on a computer or phone that is
     signed in to Cremi and clicks Allow. The token still never passes through anyone.
5. Run `python3 scripts/doctor.py` again until `RESULT: all required items present`. Report the optional items still
   missing and what that means (no torch => the song-analysis step does not run). Session opened outside the repo => remind the user to open
   a new Code tab in the repo folder before making an MV.
6. Fresh clone and the user plans to edit skills: **remind** them to work on a branch of their own (CONTRIBUTING.md).
   Only remind, never switch branches yourself.

The old Vietnamese flags (`--cai`, `--dong-y`, `--chi-bat-buoc`, `--dang-nhap`, `--khong-trinh-duyet`, `--rut-gon`)
still work and print a deprecation notice; use the English ones.

## Commands on Windows

- Claude Code on Windows runs commands with **Git Bash** (doctor reports MISSING when Git for Windows is not installed)
  => the commands in the SKILL.md files (`cd … && …`, `$VAR`, `/` paths) run exactly as on a Mac. Only the venv
  differs: `.venv/Scripts/python.exe` instead of `.venv/bin/python`.
- If you are in the PowerShell tool: `;` instead of `&&` (Windows PowerShell 5.1 has no `&&`), `$env:NAME = "…"`
  instead of `export NAME=…`, strings with `$` wrapped in single quotes `'…'`. `ffmpeg`, `cremi`,
  `python3 -I <script>` stay the same.

## Do not

- Do not install anything outside the repo without consent. No `sudo`, no Administrator PowerShell. Do not write to
  `~/.claude`, `~/.codex`.
- Do not ask for a token, no `cremi login --paste` / `--api-key`, no `install.sh --token`, do not read the clipboard.
  Do not run `cremi mcp install`, `cremi skill install`: they write to `~/.claude`, `~/.codex`, `~/.cursor`. For the
  same reason do **not** type `curl … install.sh | sh` yourself in a terminal with a TTY (that variant logs in and runs
  both commands above) — install only through `doctor.py --install --yes`. Cremi's general instructions
  (`cremi.ai/llms.txt`, `cremi.ai/skill.md`) include those two commands: skip them in this repo.
- Do not run a credit-spending command "to try it" — check with `cremi doctor`, `cremi tools`, `cremi models`,
  `cremi --json run list_video_models` (0 credits).
- To check that the skill's video model profiles still match Cremi: `python3 scripts/check-model-table.py` (0 credits).
- Do not copy CLI documentation (commands, flags, prices, login/MCP instructions) into the repo: use
  `npm view @cremi_ai/cli`, `cremi --help`, `cremi models`, https://cremi.ai/llms.txt.
