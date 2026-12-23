# Optional skill packages

Skills in `.claude/skills/` load for **everyone** who opens the repo. Packages here do **not**: each person enables the
ones they want on their own machine:

```bash
python3 -I scripts/packages.py list                 # available packages + status
python3 -I scripts/packages.py enable <package>     # enable (symlink / junction / copy into .claude/skills/<package>, gitignored)
python3 -I scripts/packages.py disable <package>    # disable
```

| Package | What it does |
|---|---|
| [sketch-to-video](sketch-to-video/README.md) | split-screen reel "pencil storyboard sheet ↔ final", cut on the beat |
| [lyric-music-video](lyric-music-video/README.md) | lyric video for an AI idol (v2): forced-aligned lyric timing (or a Suno timed-lyrics file), cuts snapped to the beat, per-idol asset library, 3 concepts checked against earlier MVs, ChatGPT (Codex CLI) for concepts / keyframe critique / fonts — makes no images, spends no credits |
| [dance-to-video](dance-to-video/README.md) | dance MV from real choreography: library of freely licensed choreography, video → anonymized depth/pose, pick + join choreography to the song's BPM (P1); 4×8 dance-block script + Three.js previs + reference compositing + 4 use cases + cost table (P2); per-block generation through the money gate (dry run by default), motion-match QA, block joining, A/B plan (P3) |

`_shared/`: modules shared between packages (beat grid, cut-on-beat QA, split-panel comparison layout) — not a skill.

Adding a package: `packages/<name>/SKILL.md` + `VERSION`, add a `/.claude/skills/<name>` line to `.gitignore`
(packages.py refuses to enable without it; `tests/test_packages.py` catches it), add a `CHANGELOG.md` entry. A package
that needs heavy libraries (torch…) keeps its venv + models in `.packages-venv/<package>`, `.packages-cache/<package>`
(gitignored, outside `packages/` so `enable --copy` does not copy the venv).
