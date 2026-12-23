# mv-song-analysis trial run — Back Porch Receipt (2026-11-25, $0)

Test project: `back-porch-receipt` (a local scratch folder, analysed with `analyze-song.py`).
Output: `song.json` (schema mv-song/1), `music-timeline.md`, `song/` (vocals.wav, whisper.json, cache).

## What ran

| Step | Result | Time |
|---|---|---|
| Environment check | ffmpeg and whisper-cli present; the system python has NO librosa/torch; a separate venv has librosa 0.11, torch 2.12, torchaudio 2.11, beat_this, demucs. Cache has HDemucs, wav2vec2, whisper large-v3. **beat_this checkpoint `final0` missing** (not downloaded) | — |
| Load + check file (SP-05) | 239.8 s, pass | 19 s |
| Beats (librosa, fallback because the checkpoint is missing) | 554 beats, BPM 143.54 ⇒ felt as 71.77 (hand-made brief: ~72 ✓); downbeats `[::4]`, phase flagged as untrusted | 18 s |
| Vocal separation HDemucs (CPU) | `song/vocals.wav`; vocal entry **0:06.6** (hand-made brief 0:06.5 ✓; Studio Director 6.53 s) | ~263 s |
| whisper large-v3 (whisper-cli, 16 kHz stem) | 322 words (no lyrics prompt) | ~100 s |
| Align the correct lyrics (52 lines) to the timings | 52/52 lines have a whisper timing, 0 lines interpolated | <1 s |
| Per-word CTC (wav2vec2 960h) | 258 words: **CTC 215 (83 %)**, whisper 30, interpolated 13 | ~30 s |
| Sections from lyrics + audio | 17 sections; see the comparison below | <1 s |
| First run total | 434 s wall, peak RAM 3.5 GB. Rerun with cache: 38–60 s | |

## Compared with the Cremi Studio Director (`music-analysis.json`, 2026-11-21) and hyperframes

- Section starts: 17 vs 17; median offset **1.2 s**, 11/17 within 2 s. Chorus 0:54.1 / 2:07.1 / 3:04.3 (Director 0:55.1 / 2:08.5 / 3:03.6; hand-made brief 0:55 / 2:08 / 3:04); bridge 2:35.1 (Director 2:35.2). The big offsets are where the Director splits off a pre-chorus (0:41.8; 1:55.1) and the skill has no pre-chorus label.
- Beats: `npx hyperframes beats` (v0.9.77, offline) 557 beats, BPM 143.4; 98 % coincide with librosa within ±70 ms (median 27 ms). Same family of algorithm ⇒ cannot check the downbeat phase.
- Line starts compared against the vocal onset re-measured on the stem ($0 yardstick, not an ear):
  - pause ≥ 1 s, n=16: skill median **128 ms** (11/16 ≤ 250 ms) · Director 380 ms (7/16).
  - pause ≥ 1.5 s, n=7: skill 172 ms · Director **48 ms**.
  - The skill tends to be consistently late by ~+105–172 ms at the clean points (the stem energy threshold catches breath/consonants earlier than CTC?). No ear check yet to know which side is right.

## Findings that need a human ear

1. **0:06.6–0:09.3**: whisper hears "Hmm"; CTC puts line 1 "I found your note in the drawer" at **0:13.9**, the Director and the hand-made brief put it at 0:06.5. The vocal entry at 0:06.5 may be a hum, with line 1 starting at 0:14. Affects chapter 1 of the hand-made brief. The script printed a warning.
2. 17 "suspect" lines (first word not CTC, or ≥⅓ of the words interpolated) are listed in `music-timeline.md` with an ffplay command.
3. The lyrics in `lyrics.txt` are a merge of 2 ASR versions (Director 51 lines + "The dog still waits there" inserted from the whisper SRT) — **not the author's lyrics**.

## Errors hit and fixed during the run

| Error | Fix |
|---|---|
| whisper prompted with the lyrics: matched 237/258, dropped the repeated chorus 2:19–2:33, invented "I don't blame the seasons" 15 s early | no prompt by default (`--whisper-prompt` turns it on); without the prompt it matches 245/258 but with a phantom repeat "You're cold on the back porch" ×6 ⇒ filter matches by contiguous cluster (4 s), drop lines that go backwards |
| whisper lines that were missed got interpolated and squeezed into 2 s | interpolation splits by the TIME WITH VOCALS on the stem |
| CTC puts the first word of a line 2–3 s early ("I'm" 71.7 s, "still" 74.6 s) | first word > 1.2 s before the second word ⇒ untrusted (extends the "Maybe" rule of R3) |
| interpolated words pushed ahead of good CTC words (L01 "found" 0.96 dropped) | settle timings anchor-first, fill-after |
| purely acoustic agglomerative sections: one 70 s "verse" swallows the chorus | sections from the LYRICS first (hook block = chorus), audio only to split blocks > 25 s |
| keys out of step with later skills (mv-storyboard reads `duration_ms`, `vocal_pauses` {start_ms,end_ms}) | add Studio-format keys at the root of song.json |

## Cost

$0. No paid API calls, no model downloads, no cremi commands.

## Still missing

- beat_this (downbeats in the right phase) has not run: you need to allow downloading the `final0` checkpoint (command in SKILL.md).
- No pre-chorus label yet; section labels are still a guess.
- CTC is English only.
- No ear review yet (needs a person).
