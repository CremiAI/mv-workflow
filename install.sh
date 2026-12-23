#!/usr/bin/env bash
# One-line install of the Cremi MV workflow (macOS; Linux is not tested):
#
#   curl -fsSL https://raw.githubusercontent.com/CremiAI/mv-workflow/main/install.sh | bash
#
# It downloads the repo, installs what is missing (Cremi CLI, ffmpeg, the Python .venv and the song-analysis models)
# with scripts/doctor.py, signs you in to Cremi in the browser (you click Allow), and prints the first thing to say to
# Claude Code or Codex. Run it again at any time: it updates the repo and installs only what is missing.
#
# Options, after `bash -s --`:  --dir <folder> (default ~/cremi-mv-workflow) · --minimal (skip the ~5 GB song-analysis
# packages: the studio-short path still works) · --no-login
# Env: CREMI_MV_REPO = git URL or local path to clone from (default: the GitHub repo).
# Nothing here costs credits, writes to ~/.claude or ~/.codex, or runs `cremi mcp install` / `cremi skill install`.

main() {
  set -euo pipefail
  local repo="${CREMI_MV_REPO:-https://github.com/CremiAI/mv-workflow}"
  local dir="$HOME/cremi-mv-workflow" minimal="" login=1 started result what="song-analysis models ~5 GB"
  while [ $# -gt 0 ]; do
    case "$1" in
      --dir) [ $# -ge 2 ] || fail "--dir needs a folder"; dir="$2"; shift 2 ;;
      --dir=*) dir="${1#--dir=}"; shift ;;
      --minimal) minimal="--minimal"; what="minimal: no song-analysis packages"; shift ;;
      --no-login) login=0; shift ;;
      -h|--help) echo "usage: curl -fsSL <url>/install.sh | bash -s -- [--dir <folder>] [--minimal] [--no-login]"; return 0 ;;
      *) fail "unknown option: $1 (see --help)" ;;
    esac
  done
  started=$(date +%s)

  step "1/4 Tools the installer needs (git, python3)"
  if [ "$(uname)" = Darwin ] && ! xcode-select -p >/dev/null 2>&1; then
    xcode-select --install >/dev/null 2>&1 || true
    fail "macOS needs its Command Line Tools first (they bring git and python3): click Install in the window that" \
         "just opened, wait until it finishes, then run the same line again."
  fi
  command -v git >/dev/null 2>&1 || fail "git is missing: install it (https://git-scm.com/downloads), then run this again."
  command -v python3 >/dev/null 2>&1 || fail "python3 is missing: install Python 3.12 (https://www.python.org), then run this again."
  echo "ok: $(git --version), $(python3 --version 2>&1)"

  step "2/4 The workflow repo -> $dir"
  if [ -d "$dir/.git" ]; then
    git -C "$dir" pull --ff-only -q </dev/null && echo "updated" || echo "kept as is (local changes; update later with: git pull)"
  elif [ -e "$dir" ] && [ -n "$(ls -A "$dir" 2>/dev/null)" ]; then
    fail "$dir exists and is not a clone of the workflow: move it away, or pass --dir <another folder>"
  else
    git clone -q --depth 1 "$repo" "$dir" </dev/null
    echo "downloaded"
  fi
  cd "$dir"

  step "3/4 Install what is missing (Cremi CLI, ffmpeg, Python packages, $what)"
  echo "This takes a few minutes the first time. Nothing here costs Cremi credits."
  bash scripts/doctor.sh --install --yes $minimal </dev/null || true

  if [ "$login" = 1 ] && [ -t 1 ] && { : </dev/tty; } 2>/dev/null; then
    step "4/4 Sign in to Cremi (the browser opens: sign in, check the code, click Allow)"
    bash scripts/doctor.sh --login </dev/tty || echo "not signed in yet: run  python3 scripts/doctor.py --login  later"
  else
    step "4/4 Sign in to Cremi: skipped here (no terminal). Later: cd \"$dir\" && python3 scripts/doctor.py --login"
  fi

  step "Check"
  if bash scripts/doctor.sh $minimal </dev/null | tail -n 1 | grep -q "all required items present"; then result=ready
  else result="not ready: run  cd \"$dir\" && python3 scripts/doctor.py  to see what is missing"; fi
  echo "Result: $result · $(( $(date +%s) - started )) s"
  cat <<EOF

Next:
  cd "$dir" && claude        # Claude Code
  cd "$dir" && codex         # Codex: trust the folder, then type /hooks and approve the money hook
Then say:  Make an MV from this song: <path to your audio file>
EOF
}

step() { printf '\n== %s\n' "$*"; }
fail() { printf 'Error: %s\n' "$*" >&2; exit 1; }

main "$@"
