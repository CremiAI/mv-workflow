# Security

## Reporting a vulnerability

Please do **not** open a public issue for a security problem. Report it privately:

1. **GitHub**: the **Security** tab of this repository → **Report a vulnerability** (private advisory), or
2. **Email**: support@cremi.ai with "Security" in the subject.

Include what you found, how to reproduce it, and the version (`VERSION`, or `workflow` in a project's
`project.json`). We will acknowledge the report and keep you informed until it is fixed. Please give us a reasonable
time to fix it before you disclose it.

## What is in scope

- The scripts, skills and hooks in this repository, in particular anything that could:
  - spend Cremi credits without the project's credit cap (`cremi-spend.py`, `cremi-submit.py`, the
    `lyric-music-video` scripts, `.claude/hooks/block-uncapped-cremi.py`);
  - expose a Cremi token, or write one into a project file, a log or the git history;
  - make the agent run commands or write files outside the repo and the project folder without asking.
- Leaks in published content (credentials, personal data) that `scripts/check-published.py` missed.

Problems in the Cremi service or the `cremi` CLI itself (`@cremi_ai/cli`) go to support@cremi.ai as well; they are
handled by the Cremi team rather than in this repository.

## Supported versions

Only the latest release receives fixes. Update with `python3 scripts/update.py`.
