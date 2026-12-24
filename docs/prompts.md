# Prompts

Say these to Claude Code or Codex, opened in the repo folder. Plain words are enough; the agent asks for what is
missing. Credit numbers are estimates: the agent shows the live price before each paid step.

## Full music video

```text
Make an MV from this song: ~/Music/my-song.mp3
```

**You get** a 16:9 master as long as the song, plus 2–3 vertical cuts. The agent asks one round of questions first
(concept direction, credit cap), then stops at each approval.
**Costs** ~1,900–2,300 credits for a 4-minute story MV with 34 scenes (estimate). Fewer scenes cost less. Plan on 7–10
hours of a person's time for one that size.

With your own idea:

```text
Make an MV from this song: ~/Music/my-song.mp3. Idea: a lighthouse keeper who waits for a ship that never comes.
Nobody sings on camera. Lyrics are in ~/Music/my-song.txt.
```

Correct lyrics in a text file, one sung line per line, give better timings than letting the agent transcribe them.

## Vertical studio short

```text
Make a studio short from this song: ~/Music/my-song.mp3. Section 0:54–1:24. Character: a woman in her twenties,
shoulder-length hair, denim jacket. Quote first, generate nothing yet.
```

**You get** a 1080×1920 clip of one character lip-syncing in a studio, over your original song, and a price table for
three video models before anything is generated. No song analysis, so the `--minimal` install is enough.

## One step at a time

| Say | You get | Cost |
|---|---|---|
| `Analyse this song: ~/Music/my-song.mp3` | BPM, sections, the time of every sung word | free |
| `Give me three concepts for this song` | three ideas of different kinds, to pick from | free as text |
| `Storyboard the MV` | scenes and shots cut on the beat, plus an error report | free |
| `Quote the clips, generate nothing` | the price of every clip | free |
| `Which clips need a redo?` | a contact sheet per clip and a keep / reject / redo list | free |
| `Edit the MV and export it` | the assembled, graded master | free |
| `Cut three Shorts from the MV` | 9:16 segments | free |

## Try it without a song

```text
Copy examples/porch-light to mv/porch-light, check its storyboard and build the image and video prompts.
Quote only, generate nothing.
```

**You get** a checked 24-second storyboard, its image and video prompts, and a price. The
[example page](../examples/README.md) goes on to one real character sheet and scene image (~42 credits).

## Optional packages

Enable the package first, then open a new session.

| Package | Say |
|---|---|
| `sketch-to-video` | `Make a sketch to video reel from this song: <file>` |
| `lyric-music-video` | `Make a lyric video from this song and these character images: <files>` |
| `dance-to-video` | `Make a dance MV from this song: <file>` |

```bash
python3 -I scripts/packages.py enable sketch-to-video
```

## Housekeeping

| Say | What happens |
|---|---|
| `Set up my machine` | checks what is missing, asks once, installs it |
| `Where is the MV at?` | steps done, next step, credits spent of the cap |
| `Raise the cap to 1500 credits` | records the new cap and the reason |
| `Update the workflow` | pulls the latest version and shows what changed |
