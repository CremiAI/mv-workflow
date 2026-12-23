@AGENTS.md

## Claude Code only

- The hook `.claude/hooks/block-uncapped-cremi.py` (declared in `.claude/settings.json`) blocks `cremi image|video`
  typed directly. Paid commands go through the money gates described in AGENTS.md. Do not disable the hook and do not
  edit `settings.json` to get around it.
- Skills load from this repo's `.claude/skills/`. Do not copy them to `~/.claude/skills` on the user's behalf.
