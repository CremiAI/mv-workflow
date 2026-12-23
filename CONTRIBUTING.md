# Contributing

Thanks for helping. Bug reports, fixes, better prompts, new measurements for the recipe book and new skills are all
welcome. By taking part you agree to the [Code of Conduct](CODE_OF_CONDUCT.md).

- **A bug or a question**: open an issue with the matching form. Quote the workflow copy that made the MV
  (`python3 -I .claude/skills/mv-make/scripts/project.py source <file.mp4>` or `workflow` in `project.json`), and
  never paste a Cremi token.
- **A security problem**: follow [SECURITY.md](SECURITY.md), not a public issue.
- **A change**: open a pull request. For anything larger than a fix (a new skill, a changed rule, a new package), open
  an issue first so we can agree on the shape before you spend time on it.

## Set up

```bash
git clone https://github.com/CremiAI/mv-workflow cremi-mv-workflow && cd cremi-mv-workflow
git switch -c <your-branch>
python3 scripts/doctor.py            # what is missing; --install --yes installs it
```

The test suite needs only Python ≥ 3.10 and ffmpeg: no Cremi account, no credits, no network.

## The money rule

Image and video generation cost real Cremi credits, so:

- **Tests never spend credits.** They put a fake `cremi` first on `PATH` (see the existing tests) and never call the
  real CLI or any paid API. A test that needs the network is a bug.
- Paid commands only run through the money gates (`cremi-spend.py` for images, `cremi-submit.py` for clips), which check
  the project's `credit_cap` before anything is sent. Do not add a path that calls `cremi image|video` or
  `cremi run generate_*` around them, and do not weaken the Claude Code hook in `.claude/hooks/`.
- Free commands (`--quote`, `--help`, `cremi tools`, `cremi models`) are fine anywhere.

## Before you open a pull request

```bash
python3 -m unittest discover -s tests            # full suite, 0 credits
python3 -I scripts/lint-skills.py                # gate sentence, repo check, AGENTS.md row
python3 -I scripts/sync-agent-skills.py          # refresh .agents/skills pointers after a skill's name/description changed
python3 -I -m compileall -q .claude scripts tests packages
python3 -I scripts/build-recipe-book.py --check  # if you touched knowledge/
python3 -I scripts/check-published.py --ref HEAD # no credentials or internal references
```

CI runs the same checks on macOS and Windows for every pull request; it must be green before merge.

## Conventions

- **Versions.** Changing a skill, script or rule ⇒ bump `VERSION` ([semver](https://semver.org): patch for a fix,
  minor for new behaviour) and add an entry at the top of [CHANGELOG.md](CHANGELOG.md). A package has its own
  `packages/<package>/VERSION`.
- **Skills.** A skill's `description` starts with the gate sentence `Use only when working in the cremi-mv-workflow
  repo`, its body starts with the `Repo check first` paragraph and has an `## Example`, and it has a row in
  [AGENTS.md](AGENTS.md). `lint-skills.py` checks all four; the layout is in [Writing a skill](#writing-a-skill). Codex and other agents load the skill through a generated pointer in
  `.agents/skills/<name>/` (`scripts/sync-agent-skills.py`; a test fails when it drifts). Test a skill change in
  Claude Code and, when it touches commands or money, in Codex too.
- **The recipe book.** Rules in the skills cite rows of `knowledge/recipe-book.md`. Edit `knowledge/recipe-book.jsonl`
  (with the evidence: what was tested, on what, with which result), then run `python3 -I scripts/build-recipe-book.py`.
  Look a rule ID up before changing the rule it backs.
- **Scripts.** Python standard library where possible; heavy libraries only in the song-analysis path
  (`requirements.txt`). Scripts run as `python3 -I <path>` from the repo root and must work in Git Bash on Windows
  (UTF-8 output, no POSIX-only calls without a fallback).
- **Never** write to global config (`~/.claude`, `~/.codex`, …) from a script, and never print tokens.
- **Commits** use [Conventional Commits](https://www.conventionalcommits.org) (`fix(mv-edit): …`, `feat: …`,
  `docs: …`).

## Writing a skill

One folder per skill, named like the skill:

```
.claude/skills/mv-example/
├── SKILL.md        what the agent follows; keep it to the steps and the rules
├── references/     detail the agent opens only when a step needs it (formats, model notes)
└── scripts/        the exact parts: Python, run as `python3 -I <path>` from the repo root
```

Start `SKILL.md` from this:

````markdown
---
name: mv-example
description: Use only when working in the cremi-mv-workflow repo (Cremi MV workflow, projects in mv/<slug>/). <What it does.> Use when the user says "<phrase>", "<phrase>". Runs after <skill>, before <skill>.
---

# mv-example — <one line>

> **Repo check first.** <copy this paragraph from another skill>

## Example

```text
<what the user says>
```

<What the agent does, the files it writes, what it costs.>

## In / out (project folder `mv/<slug>/`)

## Steps

## Review

<Where the agent stops, and what the user decides.>
````

Then add its row to [AGENTS.md](AGENTS.md), run `python3 -I scripts/sync-agent-skills.py` to generate the pointer for
Codex, and run the checks above. A workflow that not everyone needs belongs in `packages/`:
[packages/README.md](packages/README.md).

## How releases work

This repository is published from Cremi's internal repository: each release arrives as one commit on a
`release/v<version>` branch. A pull request merged here is carried into the next release, so your change stays.
Maintainers: [docs/releasing.md](docs/releasing.md).

## License

By contributing you agree that your contribution is licensed under the [MIT License](LICENSE) of this repository.
