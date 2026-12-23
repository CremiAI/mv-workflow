#!/bin/bash
# Thin wrapper: the logic lives in apply-look.py (runs on macOS and Windows). Kept because the recipe book (NG1-06, NG1-07,
# NG3-08) cites a shell entry point. Standard command: python3 -I .claude/skills/mv-edit/scripts/looks/apply-look.py <look> <in> <out> [ss] [t]
exec python3 -I "$(dirname "$0")/apply-look.py" "$@"
