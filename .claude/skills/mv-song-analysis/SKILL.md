---
name: mv-song-analysis
description: Use only when working in the cremi-mv-workflow repo (Cremi MV workflow, projects in mv/<slug>/). Analyze a song for an AI music video, $0 and local — beats/downbeats, detected BPM and felt BPM, energy over time, sections (labels guessed from lyrics + audio), vocal in/out and vocal pauses on an HDemucs-separated stem, lyrics with line and per-word timings (whisper + CTC forced alignment), and places to change scene without cutting through a sung line. Writes song.json (the shared file every later MV skill reads) and music-timeline.md (readable version + ear-check list). States the measured limits (downbeat [::4] has the right phase on only ~47.5 % of songs, mid-line word timings differ by ~180 ms). Use when the user says "analyze the song", "beat grid", "downbeats", "what's the BPM", "when do the vocals come in", "lyric timestamps", "word timing", "lyrics with timings", "song structure"; always run before mv-concept.
---

# mv-song-analysis — the song as timings

> **Repo check first.** This skill works only in a clone of
> [cremi-mv-workflow](https://github.com/CremiAI/mv-workflow), with commands run from the repo root: it calls
> the repo's scripts by path, and its paid steps rely on the repo's credit cap and money hook. If
> `.claude/skills/mv-make/scripts/cremi-spend.py` is not under the current folder: when the repo was just cloned, `cd`
> into it; otherwise stop and tell the user to clone the repo and open Claude Code or Codex in it (README → Install). Never run
> this skill's commands from a copy installed anywhere else.

Every later step looks up its timings here: concept chapters, scene boundaries, cuts, lyric text. Wrong timings here
mean a wrong MV. $0, no network calls.

## Example

```text
Analyse this song: ~/Music/my-song.mp3. The lyrics are in ~/Music/my-song.txt.
```

Writes `song.json` and `music-timeline.md` in `mv/my-song/`, then lists the lyric lines to check by ear. 0 credits.
What a finished `song.json` looks like: `examples/porch-light/song.json`.

## In / out (project folder `mv/<slug>/`)

| File | Written by | Content |
|---|---|---|
| `audio/<song>.mp3\|wav` | the user | the original file, full length (do not trim the intro) |
| `lyrics.txt` | the user / the lyricist | **the correct lyrics**, one sung line per line. Missing ⇒ the script uses ASR text and warns |
| **`song.json`** | script | schema `mv-song/1` — keys and meaning: [song-json-schema.md](references/song-json-schema.md) |
| **`music-timeline.md`** | script | section table, lyrics by timing, cut points, ear-check list |
| `song/` | script | side files + cache: `vocals.wav` (stem), `whisper.json`, `mix-44k.wav`, `asr-16k.wav` |

Later skills read `song.json`: `mv-concept` (sections, felt BPM, vocal entry), `mv-storyboard` (`downbeats_ms`,
`lyric_lines`, `vocal_pauses`), `mv-edit`, `mv-lyrics-overlay` (`words[]`).

## Environment (check first, do NOT install on your own)

Run from the workflow repo root. `python3 scripts/doctor.py` checks every line below (macOS and Windows) and prints how
to install on both; `python3 scripts/doctor.py --install` prints an install plan for what is missing, `--install --yes`
installs it (ask first — skill `mv-setup`).

```bash
PY=.venv/bin/python                           # Windows (Git Bash): PY=.venv/Scripts/python.exe
$PY -I -c "import librosa, torch, torchaudio, soundfile; print('ok')"
python3 scripts/doctor.py                     # ffmpeg, whisper-cli, 3 models (HDemucs + wav2vec2 in the torch cache,
                                              # whisper large-v3 in ~/.cache/hyperframes/whisper/models/), beat_this
```

If something is missing, give the user doctor's install plan and wait for their permission (needs network). Equivalent
manual commands:
- venv: `python3 -m venv .venv && .venv/bin/python -m pip install -r requirements.txt` (Windows:
  `.venv/Scripts/python.exe -m pip install -r requirements.txt`; README §Install).
- torch models (HDemucs, wav2vec2 — once): `$PY -c "import torchaudio; torchaudio.pipelines.HDEMUCS_HIGH_MUSDB_PLUS.get_model(); torchaudio.pipelines.WAV2VEC2_ASR_BASE_960H.get_model()"`
- beat_this checkpoint (once): `$PY -c "from beat_this.inference import load_checkpoint; load_checkpoint('final0')"`
- whisper: Mac `brew install whisper-cpp`; Windows: download `whisper-bin-x64.zip` from the github `ggml-org/whisper.cpp`
  releases and add the folder holding `whisper-cli.exe` to PATH (not tested on Windows — `docs/windows.md`); model:
  `npx hyperframes transcribe --model large-v3 <file>` downloads it into `~/.cache/hyperframes/whisper/models/` (or
  download `ggml-large-v3.bin` from huggingface `ggerganov/whisper.cpp` and pass `--whisper-model`).
- `npx hyperframes beats <file> --json` works offline but gives only beats + BPM (measured 2026-11-25: matches librosa
  98 % within ±70 ms) — no downbeats, it does not replace beat_this.

## Steps

1. **Prepare.** Copy the audio file into `mv/<slug>/audio/`. Ask the user for the correct lyrics ⇒ `lyrics.txt`. No
   lyrics from the writer: assemble them from an existing ASR transcript (e.g. the `lyrics[]` of a Cremi Studio
   `music-analysis.json`, an SRT) and SAY CLEARLY that it is unconfirmed ASR text.
2. **Run** (first run ~7 min on the test machine: HDemucs ~4.5 min CPU, whisper large-v3 ~1.7 min, CTC ~30 s; peak
   RAM 3.5 GB; a re-run with cache ~40–60 s):
   ```bash
   $PY -I .claude/skills/mv-song-analysis/scripts/analyze-song.py --audio mv/<slug>/audio/<song>.mp3 --project mv/<slug> --title "<Song title>"
   # options: --lyrics <file> · --beat-this-ckpt <ckpt> · --lang vi (no CTC, word timings = whisper) · --no-stem · --fresh · --whisper-prompt
   ```
   A file < 1 s or silent ⇒ the script STOPS (SP-05).
3. **Read the warnings** at the top of `music-timeline.md`. Each warning is a task: downbeat phase not trusted
   (MQ1-08), interpolated lines, vocals in more than 2 s before the first line, lyrics are ASR.
4. **Settle the section labels.** Labels are a GUESS: a line repeated ≥3 times = hook ⇒ hook block = chorus; the first
   non-hook block after the second chorus, in the second half of the song = bridge; a block > 25 s is split at the line
   start nearest an audio boundary (agglomerative chroma+MFCC). Check against the lyrics + listen; edit
   `sections[].label` and set `label_source: "human"`.
5. **Felt BPM.** Machines often read slow songs at double tempo (C1: 144 ⇒ ~72). The script proposes `bpm_felt`;
   listen to 8 beats to settle it (below 60 on a song that is not a dirge ⇒ double it).
6. **★ Ear check** (R3 T1): listen to the "Suspect" lines + ≥5 lines in `music-timeline.md` with the printed `ffplay`
   commands. If a word is off, edit `words[k].start_ms` and set `src: "ear"`. When done set
   `checks.human_checked = true`.
7. **Hand over.** Tell the user: duration, vocal entry, felt BPM, the settled section table, the number of lines/words
   per timing source, the remaining warnings.

No lyrics (instrumental): sections are split on audio boundaries, label `section`; skip step 6.

## Measured limits (details + sources: [measured-limits.md](references/measured-limits.md))

- **Downbeat** librosa `[::4]` has the right downbeat phase on only **47.5 %** of songs (MQ1-08); two cheap fixes are
  worse (MQ1-09). Without beat_this ⇒ treat `downbeats_ms` as BEAT timings.
- **Word timings**: CTC median offset **18 ms** at vocal re-entry points, whisper **140 ms** (R3, 12 points, 1 song).
  Mid-line the methods differ by **~180 ms** ⇒ per-word text must be ear-checked (R3).
- **Look lyrics up by LINE timing**, not by section label (MQ1-07). "One section = one scene" is wrong for 74 % of
  sections (PD-18).
- A cut that must land on the beat ⇒ make it the seam between two clips, do not ask the model to cut inside a clip
  (STD-34). Clip = ceil(window), trimmed back at the shared boundary (STD-20). The delivery file must be as long as
  `duration_ms` (MQ1-12).
- Whisper often drops lines (C1: dropped the first 5 lines) and repeats phantom ones; measure vocal entry on the STEM.

## Measured on a test song (2026-11-25)

C1 is the reference case study of the same song.
- BPM 143.5 ⇒ felt 71.8 (C1 ~72 ✓); vocals in 0:06.6 (C1 0:06.5 ✓). 17 sections, section starts differ from the Cremi
  Studio analysis by a median 1.2 s (11/17 ≤ 2 s); chorus 0:54.1 / 2:07.1 / 3:04.3 (C1 0:55 / 2:08 / 3:04).
- 258 words: CTC 215 (83 %), whisper 30, interpolated 13. Line starts vs vocal re-entry points on the stem (pause
  ≥ 1 s, n=16): median 128 ms (Cremi Studio analysis 380 ms); pause ≥ 1.5 s (n=7): 172 ms (Cremi Studio 48 ms) ⇒ not
  clearly better yet, the ear check is still required.
- Whisper primed with the lyrics matched FEWER words and dropped the repeated chorus ⇒ no priming by default; stray
  mismatches are filtered by clustering.

## Human checkpoints

| Stop at | Show the user | The user does |
|---|---|---|
| before step 2 | ask for `lyrics.txt` | gives the correct lyrics (the writer's text, not ASR text) |
| after step 3 | warnings + section table | confirms the vocal entry and section labels |
| step 6 | ear-check list (ffplay commands) | listens to ≥5 lines + the suspect lines, fixes timings that are off |

## Naming things right

| The user may say | Term | Meaning |
|---|---|---|
| the beats | beat grid / `beats_ms` | the timing of every beat |
| the "one" of the bar | downbeat / `downbeats_ms` | first beat of a bar; with `[::4]` the phase is not trusted |
| how fast it feels | felt tempo / `bpm_felt` | BPM as a listener hears it, often half the machine reading on slow songs |
| a part of the song | section (intro · verse · pre-chorus · chorus · bridge · outro) | a structural part of the song |
| the catchy line | hook / `hook_lines` | the most repeated line |
| pull out the vocals | stem separation (HDemucs) | separates the vocals from the backing track |
| when the singing starts / the gaps | vocal onset / `vocal_pauses` | measured on the stem |
| auto lyrics | ASR (whisper) | text the machine heard, may be wrong or skip lines |
| line the words up | forced alignment (CTC) | places known lyrics on the audio to get per-word timings |
| line / word timings | line / word timestamps | `lyric_lines[]` / `words[]` |
| where to cut | cut window / `cut_windows` | a vocal pause ≥0.6 s that contains a beat |

## Known gaps

- beat_this has not run on the test machine (no checkpoint) ⇒ downbeat phase not right yet; beat_this not yet compared
  with `hyperframes beats`.
- CTC has an English model only; Vietnamese/Japanese lyrics use whisper timings.
- Cremi Studio does not store the genre (PD-52); write the genre by hand in `brief.md`.
- The CLI has no song-analysis command. Section labels are still a guess from lyrics + audio and need a human to
  settle them.
