# Measured limits — read before trusting a number in song.json

| Item | Measured | Consequence for later skills | Source |
|---|---|---|---|
| Downbeat "take every 4th librosa beat" | downbeat phase right on **47.5 %** of 4/4 songs (Ballroom n=698; random baseline 23 %); downbeat F1 0.331 vs beat_this 0.982; the most common error is off by exactly 1 beat (22.7 %) | `downbeat_phase_reliable=false` ⇒ treat `downbeats_ms` as BEAT timings, not bar starts | MQ1-08 |
| Two cheap fixes for the downbeat phase (pick the phase by strong onsets; `trim=False`) | both WORSE on real music (0.013 vs 0.225; 47.5 % → 38.9 %) | do not propose them again; for the right phase use beat_this | MQ1-09 |
| Word timings at vocal re-entry points (12 points, 1 song) | CTC median offset **18 ms** (82 % ≤50 ms) · Cremi MV Editor onset 35 ms · even interpolation 82 ms · whisper large-v3 **140 ms** · CTC + fill rule 22 ms | prefer `src: ctc`; `whisper`/`interpolated` are weak timings | R3 |
| Word timings MID-line | no independent ruler; CTC ↔ MV Editor median difference 177 ms (p90 709), CTC ↔ whisper **~180 ms** ⇒ some words are off by ±0.2 s | per-word text (template B) must be ear-checked | R3 |
| LINE-only lyric timings (an analysis that has line timestamps but no words) | line starts off the vocals by a large margin; lines glued together (end = next line's start) | do not use such a line's `end_ms` as a cut point | R3; MQ1-07 |
| CTC with a wide window | a line's first word can be pulled ~600 ms early to the window edge ("Maybe") ⇒ the script drops its confidence to 0 | re-listen to any line whose `words[0].src` ≠ ctc | R3 |
| Whisper drops lines | C1: whisper missed the first 5 lines, wrote `[MUSIC]` until 0:30 while the vocals came in at 0:06.5 | always measure vocal entry on the STEM, not on ASR text | C1 part 2, 4.3 |
| Lyrics by section label | sung-shot prompts took the lyrics of the parent section ⇒ ~3/4 of the words were not sung at that moment (precision p50 0.243) | look lyrics up by the LINE timing being sung | MQ1-07 |
| "One section = one scene" | wrong for **74 %** of sections (already split into ≥2 windows) | the storyboard splits scenes by window, not by section | PD-18 |
| Cuts the model places INSIDE a clip | on the beat only at chance level (42 % vs 43 %); seams BETWEEN clips on the beat 67 % (chance ~35 %) | a cut that must land on the beat ⇒ make it a seam between two clips | STD-34 (in conflict) |
| Snapping cuts to downbeats at the assembly step | no material left: clip surplus median +0.70 s, 35 % of seams negative | place scene boundaries on the beat FROM THE SCENE SPLIT | MQ1-11 (in conflict) |
| Fractional windows vs models that take whole seconds | rounding to nearest ⇒ cuts off by up to ±500 ms | clip = ceil(window), trimmed back at the shared boundary | STD-20 |
| Delivery file shorter than the song | 24/24 files end BEFORE the song (−0.004…−0.635 s) | acceptance: video length = `duration_ms` ± 1 frame | MQ1-12 (V2 only, still worth checking) |
| Genre | Cremi Studio almost never stores it (brief.genre 64/2,078) | no "by genre" rules yet; write the genre by hand into the brief | PD-52 |
| Lipsync/Live without timed lyrics | Cremi Studio's Live generator loops until it runs out of turns | sung types: `lyric_lines` with timings are mandatory | RS2-28 |
| Broken / 0 s / silent file | blocking at upload removed the "Silence" case (0/1,589) | the script STOPS when < 1 s or peak < −60 dBFS | SP-05 |
| Lyrics Loop (history) | per-word ASR on the stem reached 87–95 % of lines | evidence: ASR on the STEM beats ASR on the mix; not a rule | STD-25 (shipped, expired) |

## Measured on a test song (2026-11-25, test machine)

The numbers of the test run are summarized in SKILL.md, section "Measured on a test song" (the full results file is in
the private `knowledge/` folder, not in the public release).

## Not measured yet

- beat_this on the test machine (checkpoint `final0` not in the cache; not downloaded during the test).
- `hyperframes beats` vs beat_this: only compared with librosa.
- CTC for lyrics that are not English (the 960h model only knows A–Z').
