# Changelog

Newest first.

## 0.16.1 — 2026-12-23

Documentation for the launch; no change to how an MV is made.

- **README** rewritten: what you get, music videos made with Cremi, the one-line install, prompts to copy, and typical
  credit costs. The details moved to `docs/`: how it works, prompts, install, commands, privacy.
- **Every skill has an `## Example`**: what you say and what you get. `lint-skills.py` now requires it. The three
  packages have one too (dance-to-video 0.4.1, lyric-music-video 2.2.1, sketch-to-video 0.2.1).
- **CONTRIBUTING** shows the layout of a skill and a template to start a new one.

## 0.16.0 — 2026-12-23 · first public release

The first public edition of the Cremi MV workflow: agent skills that take one song to a finished AI music video in
Claude Code or Codex. Every image and clip is made with the Cremi CLI (`@cremi_ai/cli@0.8`).

- **The steps:** song analysis (BPM, sections, per-word lyric timing), three concepts, character and design sheets,
  storyboard and shot list, image and video prompts per model (MiniMax H3, Seedance 2.0 / 2.5, Kling), rendering
  through Cremi, clip QA, edit and export. A shortcut for a vertical 9:16 lip-sync studio short.
- **One-line install** for macOS (`install.sh`) and Windows (`install.ps1`): downloads the repo, installs what is
  missing (Cremi CLI, ffmpeg, Python `.venv`, song-analysis models), signs in to Cremi in the browser. `--minimal`
  skips the ~5 GB song-analysis packages. Tested on fresh macOS and Windows runners (`.github/workflows/install.yml`).
- **Money gates:** one credit cap per project; paid commands go through `cremi-spend.py` (images) and
  `cremi-submit.py` (clips), which stop before the command when there is no cap or it would go over. A hook blocks a
  paid command typed directly (Claude Code; Codex once the folder is trusted and the hook approved). Quotes are free.
- **Works with Claude Code and Codex:** `.claude/skills/` plus `.agents/skills/` pointer skills; `.codex/` carries
  the same hook and turns on the network for `cremi`.
- **`examples/porch-light/`:** an original 24-second song section with a storyboard, to try the free steps.
- **Optional packages** (`packages/`, enable with `scripts/packages.py`): sketch-to-video, lyric-music-video,
  dance-to-video.
- **Recipe book** (`knowledge/recipe-book.md`): the rules the skills cite, each with its evidence.
