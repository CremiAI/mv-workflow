<p align="center">
  <a href="#made-with-cremi"><img src="docs/media/hero.webp" alt="Shots from four AI music videos made with Cremi: a mirrored gallery, a sailing yacht, a room of pink telephones, a haunted carnival, a ballroom dance" width="800"></a>
</p>

<h1 align="center">Cremi MV workflow</h1>

<p align="center"><strong>Turn one song into a finished AI music video, from your coding agent.</strong><br>
Claude Code or Codex does the work. You approve the faces, the frames and the budget.</p>

<p align="center">
  <a href="https://github.com/CremiAI/mv-workflow/actions/workflows/check.yml"><img src="https://github.com/CremiAI/mv-workflow/actions/workflows/check.yml/badge.svg" alt="CI"></a>
  <a href="https://github.com/CremiAI/mv-workflow/releases"><img src="https://img.shields.io/github/v/release/CremiAI/mv-workflow?sort=semver" alt="Release"></a>
  <a href="https://www.npmjs.com/package/@cremi_ai/cli"><img src="https://img.shields.io/npm/v/%40cremi_ai%2Fcli?label=Cremi%20CLI" alt="Cremi CLI on npm"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue.svg" alt="License: MIT"></a>
</p>

<p align="center">
  <a href="#install">Install</a> &nbsp;·&nbsp;
  <a href="#try-these-prompts">Prompts</a> &nbsp;·&nbsp;
  <a href="#how-it-works">How it works</a> &nbsp;·&nbsp;
  <a href="#skills">Skills</a> &nbsp;·&nbsp;
  <a href="docs/README.md">Docs</a> &nbsp;·&nbsp;
  <a href="https://cremi.ai">cremi.ai</a>
</p>

---

Give your agent an audio file. It finds the beat and times every sung word, pitches three concepts, casts the
characters, writes the storyboard, generates the images and clips with [Cremi](https://cremi.ai), checks them, and cuts
the video to the song. You get a 16:9 master and vertical cuts for Shorts.

- **Cut to the music.** Scene changes sit on measured downbeats, and avoid cutting through a sung line.
- **The same face in every scene.** Each character gets an approved sheet first. A scene image without one is held back.
- **You approve before money is spent.** Pictures before video, a quote before every render, one credit cap per project.
- **Rules with evidence.** The skills cite a [recipe book](knowledge/recipe-book.md) of what was A/B-tested and measured.
- **Your files stay yours.** Plain JSON and Markdown in one folder on your machine. No telemetry.

## Install

macOS (Terminal):

```bash
curl -fsSL https://raw.githubusercontent.com/CremiAI/mv-workflow/main/install.sh | bash
```

Windows (PowerShell):

```powershell
irm https://raw.githubusercontent.com/CremiAI/mv-workflow/main/install.ps1 | iex
```

This downloads the repo to `~/cremi-mv-workflow`, installs what is missing (the Cremi CLI, ffmpeg, Python packages and
song-analysis models, ~5 GB), and opens the browser so you can sign in to Cremi. It took 2–6 minutes on fresh machines
and spends no credits. Read it first if you like: [`install.sh`](install.sh), [`install.ps1`](install.ps1).

Then open your agent **in that folder** and give it a song:

```bash
cd ~/cremi-mv-workflow && claude     # or: codex
```

```text
Make an MV from this song: ~/Music/my-song.mp3
```

You need a [Cremi account](https://cremi.ai) (images and clips cost Cremi credits, everything else runs locally for
free) and Claude Code or Codex.

<details>
<summary><strong>Other ways to install</strong>: let the agent do it, by hand, or without the 5 GB</summary>

**Let the agent do it.** Paste this into Claude Code or Codex, opened in any folder:

```text
Clone https://github.com/CremiAI/mv-workflow into a folder named cremi-mv-workflow, open it, read .claude/skills/mv-setup/SKILL.md in it and set up my machine exactly as that file says.
```

**By hand.**

```bash
npm install -g @cremi_ai/cli@0.8 && cremi login      # the Cremi CLI, Node ≥ 18
git clone https://github.com/CremiAI/mv-workflow cremi-mv-workflow && cd cremi-mv-workflow
python3 scripts/doctor.py                            # lists what is missing
python3 scripts/doctor.py --install --yes            # installs it
```

**Without the song-analysis packages** (enough for the vertical studio short):

```bash
curl -fsSL https://raw.githubusercontent.com/CremiAI/mv-workflow/main/install.sh | bash -s -- --minimal
```

**Codex:** answer yes when it asks to trust the folder, then approve the money hook in `/hooks`. Without that, Codex's
sandbox has no network and every `cremi` command fails.

Requirements, updating and removing: [docs/install.md](docs/install.md).
</details>

## Made with Cremi

Released by Cremi on YouTube, made with the same Cremi generation tools this workflow drives. Click to watch.

<table>
  <tr>
    <td align="center" width="50%"><a href="https://www.youtube.com/watch?v=Rg8yDRoqhlI"><img src="docs/media/ave-where-the-water-goes.jpg" alt="Watch AVE, Where The Water Goes"></a><br><strong>AVE, Where The Water Goes</strong><br><sub>Korean electronic pop · story on one location</sub></td>
    <td align="center" width="50%"><a href="https://www.youtube.com/watch?v=tYn7PdtaS6A"><img src="docs/media/ari-monroe-do-it-my-way.jpg" alt="Watch Ari Monroe, Do It My Way"></a><br><strong>Ari Monroe, Do It My Way</strong><br><sub>Pop · choreography and wardrobe changes</sub></td>
  </tr>
  <tr>
    <td align="center" width="50%"><a href="https://www.youtube.com/watch?v=UJlH9j0KnRc"><img src="docs/media/sabrina-vale-midnight.jpg" alt="Watch Sabrina Vale, Midnight"></a><br><strong>Sabrina Vale, Midnight</strong><br><sub>Halloween pop · gothic world</sub></td>
    <td align="center" width="50%"><a href="https://www.youtube.com/watch?v=6Jaw0G2pe1s"><img src="docs/media/ari-monroe-why-not-tonight.jpg" alt="Watch Ari Monroe, Why Not Tonight"></a><br><strong>Ari Monroe, Why Not Tonight</strong><br><sub>Pop · one singer, many sets</sub></td>
  </tr>
</table>

More on [Cremi's YouTube channel](https://www.youtube.com/@CremiAI).

## Try these prompts

**A full music video**

```text
Make an MV from this song: ~/Music/my-song.mp3. Cinematic, a lighthouse keeper who waits for a ship.
Tell me what it will cost before you spend anything.
```

**A vertical lip-sync short** (no song analysis, at most 3 questions)

```text
Make a studio short from this song: ~/Music/my-song.mp3. Section 0:54–1:24. Character: a woman in her twenties,
shoulder-length hair, denim jacket. Quote first, generate nothing yet.
```

**Free, without a song of your own**

```text
Copy examples/porch-light to mv/porch-light, check its storyboard and build the image and video prompts.
Quote only, generate nothing.
```

**Pick up where you left off**

```text
Where is the MV at?
```

More, with what each one makes and costs: [docs/prompts.md](docs/prompts.md).

## How it works

There is no app and no server. Your agent reads one skill per step, runs small local scripts for the exact parts (beat
grid, lyric timing, prompt assembly, cuts, grade), and calls the Cremi CLI for images and clips.

```mermaid
flowchart LR
  A([Your song]) --> B[Analyse<br/>beats, words]
  B --> C[3 concepts]
  C -->|★ pick one| D[Character and<br/>design sheets]
  D -->|★ approve faces| E[Storyboard]
  E -->|★ approve scenes| F[Scene images]
  F -->|★ approve frames| G[Clips]
  G -->|★ keep or redo| H[Edit and grade]
  H --> I([16:9 master<br/>+ 9:16 Shorts])
```

★ is where the agent stops for you. Ask for the status at any time and it prints the real state of the project. This is
the bundled example:

```text
✓ 1 mv-song-analysis   song.json
– 2 mv-concept         skipped — no concept.md, the storyboard was written without one
· 3–4 sheets           ★ you approve faces, clothes, pets, props against the concept image
✓ 5 mv-storyboard      3 scenes, ends 24.0 s / song 24.0 s · ★ you review each chapter
· 6 mv-image-prompt    ★ you approve the scene images (clips follow the images)
…
Credits: spent 0 cr / cap NOT SET — ask the user once before the first paid step
Next step: 3–4 sheets
```

The full walk-through, with the file each step writes: [docs/how-it-works.md](docs/how-it-works.md).

## Skills

Each skill is one folder in [`.claude/skills/`](.claude/skills) with a `SKILL.md` the agent follows.

| Skill | What it does | Credits |
|---|---|---|
| [mv-make](.claude/skills/mv-make/SKILL.md) | runs the whole MV, step by step. **Start here** | – |
| [mv-setup](.claude/skills/mv-setup/SKILL.md) | checks and sets up your machine | free |
| [mv-song-analysis](.claude/skills/mv-song-analysis/SKILL.md) | BPM, downbeats, sections, the time of every sung word | free |
| [mv-concept](.claude/skills/mv-concept/SKILL.md) | three different ideas, then the one you pick in full | concept image |
| [mv-character-sheet](.claude/skills/mv-character-sheet/SKILL.md) | the cast, with locked identities | images |
| [mv-design-sheets](.claude/skills/mv-design-sheets/SKILL.md) | wardrobe, locations, props | images |
| [mv-storyboard](.claude/skills/mv-storyboard/SKILL.md) | scenes and shots, cut on the beat | free |
| [mv-image-prompt](.claude/skills/mv-image-prompt/SKILL.md) | scene images, first and last frames | images |
| [mv-video-prompt](.claude/skills/mv-video-prompt/SKILL.md) | a prompt per clip for each video model, and a quote | free |
| [mv-render-cremi](.claude/skills/mv-render-cremi/SKILL.md) | sends the clips to Cremi and downloads them | video |
| [mv-clip-qa](.claude/skills/mv-clip-qa/SKILL.md) | keep, reject or redo each clip; the check before you publish | free |
| [mv-edit](.claude/skills/mv-edit/SKILL.md) | cut, transitions, grade, export, Shorts | free |
| [mv-short-studio](.claude/skills/mv-short-studio/SKILL.md) | shortcut: a 9:16 short of a character singing in a studio | images + video |

Three optional packages load only when you enable them (`python3 -I scripts/packages.py enable <package>`):
[sketch-to-video](packages/sketch-to-video/README.md) (pencil storyboard ↔ final shot, split screen),
[lyric-music-video](packages/lyric-music-video/README.md) (lyric video for an AI artist) and
[dance-to-video](packages/dance-to-video/README.md) (dance MV from real choreography).

## Credits and the money cap

- The agent asks you **once** for a credit cap per project, before the first paid step.
- Paid commands only run through two scripts. With no cap, or when a command would go over it, they stop **before**
  anything is sent. Claude Code and Codex also run a hook that blocks a paid command typed around them.
- Prices are read live from Cremi, so you see the number before each paid step. Quotes are free.

```text
STOP: ./project.json has no credit_cap. Ask the user ONCE for a cap for the whole project … Nothing was run.
```

What to expect (always check the live quote):

| Project | Credits |
|---|---|
| The [example](examples/README.md): one character sheet and one scene image | ~42 |
| A 3-minute lyric video, 16 shots, first cut | ~450–700 |
| A 4-minute story MV, 34 scenes, with ~20% of clips redone | ~1,900–2,300 (estimate) |

Plans and top-ups: [cremi.ai/pricing](https://cremi.ai/pricing).

## Works with

| Agent | Status | Blocks paid commands typed directly |
|---|---|---|
| [Claude Code](https://claude.com/claude-code) (CLI, or Claude Desktop → Code tab) | used daily | yes |
| [Codex](https://developers.openai.com/codex) (CLI, IDE extension, app) | tested with Codex CLI 0.179 | yes, once you trust the folder and approve the hook |
| Cursor, Gemini CLI, GitHub Copilot, OpenCode | should work, not tested | no; the cap in the scripts still applies |

Developed on macOS. The setup and studio-short paths are also tested on Windows in CI; the other steps have not been run
end to end there yet ([docs/windows.md](docs/windows.md)).

## Privacy and network

No telemetry: nothing in this repo reports usage, errors or analytics. Songs, lyrics and projects stay in `mv/<slug>/` on
your machine, except what you send to Cremi to generate. Every connection, and what it carries:
[docs/privacy.md](docs/privacy.md).

## Docs

[How it works](docs/how-it-works.md) · [Prompts](docs/prompts.md) · [Install and update](docs/install.md) ·
[Commands](docs/commands.md) · [Windows](docs/windows.md) · [Known issues](docs/known-issues.md) ·
[Example project](examples/README.md) · [Changelog](CHANGELOG.md)

## Contributing

Bug reports, fixes, measurements for the recipe book and new skills are welcome. Start with
[CONTRIBUTING.md](CONTRIBUTING.md); the tests need no Cremi account and spend no credits. Security problems go through
[SECURITY.md](SECURITY.md), not a public issue.

## About Cremi

[Cremi](https://cremi.ai) turns songs into music videos. Prefer a browser to a terminal?
[Cremi Studio](https://cremi.ai/studio/create) does the same job there. Building your own agent? See the
[Cremi CLI](https://cremi.ai/docs/cli) and [MCP server](https://cremi.ai/docs/mcp).

[Website](https://cremi.ai) · [YouTube](https://www.youtube.com/@CremiAI) · [X](https://x.com/CremiAI_) ·
[Discord](https://discord.gg/NfapwCxCnd) · support@cremi.ai

## License

Code and docs: [MIT](LICENSE) © 2026 Cremi AI. The pictures in [`docs/media/`](docs/media/README.md) are © Cremi AI and
not covered by MIT. Bundled third-party files keep their own licences: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
