#!/bin/bash
# Thin wrapper (macOS / Linux / Git Bash): all the work is in scripts/doctor.py, same flags.
#   scripts/doctor.sh [--install [--yes] [--required-only]] [--login [--no-browser]] [--minimal]
# Windows PowerShell: scripts\doctor.ps1
# doctor.py runs on python 3.8+ (on a python older than 3.10 it reports MISSING itself and prints how to install a newer one).
HERE="$(cd "$(dirname "$0")" && pwd)"
for p in /opt/homebrew/bin/python3 /usr/local/bin/python3 python3 python; do
  if "$p" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 8) else 1)' >/dev/null 2>&1; then
    exec "$p" "$HERE/doctor.py" "$@"
  fi
done
echo "MISSING python >= 3.10 — Mac: brew install python@3.12 (no Homebrew yet: https://brew.sh)"
echo "Windows: winget install -e --id 9NQ7512CXL7T then py install 3.12 (or run scripts\\doctor.ps1)"
exit 1
