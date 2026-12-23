# Commands

You normally type none of these: you talk to the agent, and the skills call the scripts. They are listed for debugging
and for people who script their own runs. Run them from the repo root.

| Command | What it does |
|---|---|
| `python3 scripts/doctor.py [--install --yes] [--minimal] [--login]` | machine check / install / browser login |
| `python3 scripts/update.py [--check]` | `git pull --ff-only`, then show the new CHANGELOG entries |
| `python3 -I scripts/packages.py list\|enable\|disable <package>` | optional packages |
| `python3 scripts/install-global.py install\|list\|remove <skill>` | copy one skill to `~/.claude/skills` (opt-in) |
| `python3 -I scripts/migrate-project.py mv/<slug>` | upgrade a project made before 0.15.0 |
| `python3 -I .claude/skills/mv-make/scripts/project.py create\|cap\|status\|source …` | project folder, cap, progress, provenance of an exported file |
| `python3 -I .claude/skills/mv-make/scripts/cremi-spend.py <project> -- cremi image …` | money gate for images |
| `python3 -I .claude/skills/mv-render-cremi/scripts/cremi-submit.py quote\|submit\|poll\|total mv/<slug>` | money gate for clips |
| `python3 scripts/check-model-table.py` | compare the skill's model table with Cremi's live list (0 credits) |
| `python3 -I scripts/check-published.py [--ref <branch> \| <folder>]` | scan a branch or folder for credentials and internal references before publishing |
| `python3 -I scripts/lint-skills.py` | lint the skills (gate sentence, repo check, example, AGENTS.md index) |
| `python3 -I scripts/build-recipe-book.py [--check]` | regenerate `knowledge/recipe-book.md` from its JSONL |

Exit codes of the two money gates: `3` = the project has no credit cap, `4` = the command would go over it. Either way
nothing was sent.

Optional packages have their own scripts, described in each package's README: [packages/](../packages/README.md).
