# `song.json` format (schema `mv-song/1`) — the shared file every later skill reads

Keys use the same names as Cremi Studio's `music-analysis.json` where the meaning is the same (`bpm`,
`beats_ms`/`downbeats_ms`, `vocal_pauses`, `vocal_activity` as `{start_ms, end_ms}`), so later skills' scripts can read
both. Every timing is **ms from the start of the original audio file** (intro not trimmed).

| Key | Type | Meaning | Used by |
|---|---|---|---|
| `source` | `{file, title, sha1, duration_ms}` | the analyzed file; sha1 tells whether the song changed | every skill |
| `duration_ms` | int | song length; the delivery file must match it (MQ1-12) | storyboard, edit |
| `bpm` | float | BPM as the machine reads it (same meaning as Cremi Studio) | — |
| `bpm_felt`, `bpm_candidates` | float, [float] | felt BPM (a guess: machines often read slow songs at double tempo) — a human settles it by ear | concept (`Energy:`), edit |
| `beat_engine` | `beat_this` \| `librosa` | | |
| `downbeat_phase_reliable` | bool | `false` ⇒ `downbeats_ms` = `beats_ms[::4]`, downbeat phase right only ~47.5 % of the time (MQ1-08) | storyboard, edit |
| `beats_ms`, `downbeats_ms` | [int] | beat grid / downbeats | storyboard, edit |
| `energy` | `{hop_ms, rms_db[], level[]}` | loudness every 500 ms (dB) and normalized 0–1 (p5–p95) | concept (light–dark per section), edit |
| `sections[]` | `{id, label, label_source, group, start_ms, end_ms, energy, rms_db, loudness, vocal_ratio, has_vocal, hook_lines, lines[]}` | sections; `label` is a GUESS (`label_source: auto`) until a human edits it and sets `human`; `group` = letter for similar-sounding sections (A, B…); `lines` = lyric line indexes | concept, storyboard |
| `vocal_in_ms`, `vocal_out_ms` | int | vocals in / out, measured on the stem | concept (opening), edit |
| `vocal_activity[]`, `vocal_pauses[]` | `{start_ms, end_ms}` | regions with vocals / pauses ≥ 0.25 s | storyboard (cut points) |
| `hook_lines` | [str] | lines repeated ≥3 times (hook candidates) | concept |
| `lyrics_source` | `user` \| `asr` | `asr` ⇒ the lyrics are not right yet, replace them with lyrics from the user | every skill |
| `lyric_lines[]` | `{text, start_ms, end_ms, section, line_src, words[]}` | lyric lines with timings; `line_src`: `whisper` \| `interpolated` | storyboard (lyrics by line timing — MQ1-07), video-prompt, lyrics-overlay |
| `lyric_lines[].words[]` | `{text, start_ms, end_ms, src, ctc_score?}` | per-word timings; `src`: `ctc` \| `whisper` \| `interpolated` (\| `ear` after a manual fix) | lyrics-overlay, edit |
| `cut_windows[]` | `{pause: [a,b], beats_in_pause: [ms]}` | vocal pauses ≥ 0.6 s and the beats inside them | storyboard |
| `checks` | `{word_src_counts, lines, warnings[], human_checked, made_at}` | `human_checked` becomes `true` after the 5-line ear check | every skill |

## Manual edits after the check

- Section label: edit `sections[i].label`, set `label_source: "human"`. Merge/split sections: edit `start_ms`/`end_ms`
  so they stay contiguous, update `lines`.
- A word timing that sounds wrong: edit `words[k].start_ms`, set `src: "ear"`.
- Felt BPM: edit `bpm_felt`.
- Done: `checks.human_checked = true`, write the time into the ear-check part of `music-timeline.md`.

## `music-timeline.md`

The readable version for people and for the concept step: header (duration, BPM, vocal entry, warnings), section table,
lyrics by line timing (with counts of word-timing sources), scene changes that do not cut through a sung line, 5
ear-check lines with an `ffplay` command.
**Re-running the script overwrites `song.json` and `music-timeline.md`** (the `song/vocals.wav` and `song/whisper.json`
cache is kept, so it is faster than the first run): manual edits are the LAST step; to change the lyrics, edit
`lyrics.txt` and run again, do not edit the text in `song.json`.
