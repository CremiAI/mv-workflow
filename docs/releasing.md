# Releasing

The public repository is built from the internal one by `scripts/build-public-snapshot.py`. It exports the tracked
files of a ref, leaves out `knowledge/internal/` and the Mixkit preview images, requires a `LICENSE`, runs
`scripts/check-published.py` on the result, and commits as **Cremi AI <noreply@cremi.ai>** with the global git config
ignored and the date in UTC. It never creates a repository, never pushes and never tags: those steps are printed for a
person to run.

## Before any release

1. Merge the release work into `main` of the internal repo; CI green on macOS and Windows.
2. `VERSION` bumped, the `CHANGELOG.md` entry written, release notes in `docs/release-notes/v<VERSION>.md`.
3. Checks on the ref you will export:

   ```bash
   python3 -m unittest discover -s tests
   python3 -I scripts/lint-skills.py
   python3 -I scripts/build-recipe-book.py --check
   python3 -I scripts/check-published.py --ref main
   ```

## First release (once)

```bash
python3 -I scripts/build-public-snapshot.py --ref main --out ../cremi-mv-workflow-public
cd ../cremi-mv-workflow-public
gitleaks detect --source . --no-banner        # optional second scanner
python3 -m unittest discover -s tests         # the suite also passes inside the snapshot
```

Then, by a maintainer with org rights (the script does none of this):

```bash
gh repo create CremiAI/mv-workflow --private --source . --remote origin   # review on GitHub while still private
git push -u origin main
git tag -a v<VERSION> -m "v<VERSION>" && git push origin v<VERSION>
gh release create v<VERSION> --title "v<VERSION>" --notes-file <internal repo>/docs/release-notes/v<VERSION>.md
gh repo edit CremiAI/mv-workflow --visibility public --accept-visibility-change-consequences
```

The public repository is **`CremiAI/mv-workflow`** (first release 2026-12-23); the internal one keeps the name
`cremi-mv-workflow` and stays private. Two names on purpose: an internal clone's `origin` can never point at the
public repository, so a stray `git push` cannot publish internal history. Clone it into a `cremi-mv-workflow` folder.

**After the repository is public** (the README badges only render then; while private they show "repo not found"):

- [ ] Open the repo page logged out (private window): the README renders, the pictures load, and all four badges show a value —
      CI `passing` (the `check` workflow ran on `main`), `release v<VERSION>` (the GitHub release exists; a tag alone is
      not enough), `Cremi CLI v…`, `license MIT`.
- [ ] `gh release view v<VERSION> -R CremiAI/mv-workflow` shows the notes.
- [ ] A clean clone passes the newcomer path in `examples/README.md` §1 (0 credits) and
      `python3 scripts/doctor.py` runs.
- [ ] The same clone in Codex: trust the folder, approve the hook in `/hooks`, ask for the example's free steps —
      the skills load from `.agents/skills/` and `cremi doctor` inside Codex says "Connected : yes".
- [ ] The links in README → `examples/`, `SECURITY.md`, `CONTRIBUTING.md`, `LICENSE` open.

Repository settings to turn on (GitHub UI or `gh api`): private vulnerability reporting (SECURITY.md points to it),
secret scanning and push protection, Dependabot alerts, branch protection on `main` requiring the `check` workflow,
Discussions if they will be answered. Set description, topics and homepage.

## Every later release

```bash
git clone https://github.com/CremiAI/mv-workflow ../public-clone      # or pull an existing clone of main
python3 -I scripts/build-public-snapshot.py --ref main --update ../public-clone
```

It creates `release/v<VERSION>` in the clone with one commit whose tree is the new export, lists the files it adds and
removes, and prints the push, pull-request and tag commands. Review the diff (`git -C ../public-clone diff main`), push
the branch, open the pull request on the public repo, let CI run, merge, then tag and publish the release:

```bash
git -C ../public-clone switch main && git -C ../public-clone pull
git -C ../public-clone tag -a v<VERSION> -m "v<VERSION>" && git -C ../public-clone push origin v<VERSION>
gh release create v<VERSION> -R CremiAI/mv-workflow --title "v<VERSION>" --notes-file docs/release-notes/v<VERSION>.md
```

Then run the "After the repository is public" checklist above again.

**Pull requests merged on the public repo.** The internal repo is the source of truth, so the next export would
overwrite them. `--update` therefore stops when any file changed on the public repo after the last release commit (the
newest commit by the release author) and lists those files. Port each change into the internal repo (same content,
credit the contributor in the CHANGELOG), then rerun with `--ported`.

Nothing to release (the export equals the public tree) ⇒ the script says so and makes no branch.
