# Cuts and transitions (R2 research, recipe book editing-rhythm layer)

## EDL format (`edit/edl.json`)

```json
{"fps": 24, "audio": "audio/back-porch-receipt.mp3", "song_s": 239.88,
 "segments": [{"id": "S01", "src": "clips/S01.mp4", "t0": 0.0, "t1": 9.29, "in": 0.5,
               "zoom": 1.25, "zc": [0.5, 0.45]}],
 "transitions": [{"at": 55.983, "type": "flash", "dur": 0.167, "align": "after"}]}
```

- `t0/t1`: absolute seconds in the song (from the storyboard). `in`: second inside the clip where the segment starts (≥ 0). `src: null` = black placeholder frames.
- `slice`: seconds from the scene edge `t0` to the edge of the audio slice the clip was generated from
  (`clips/audio/slices.json`; a singing scene starts at the vocal entry — NG5-01). The cut stays at `t0`; the `slice`
  gap holds the clip's first frame. Never typed by hand: make-edl.py reads the record.
- `lipsync_comp_ms`: picture delay in milliseconds for a lip-sync scene, measured per clip by `measure-lipsync-offset.py`
  (positive = mouth early ⇒ hold the first frame, then run the clip; negative = drop the start of the clip). Never type a
  constant: the offset belongs to each generation (R5).
- `zoom/zc`: punch-in for the whole segment. For a punch-in in the middle of a take: split the segment in two with the same `src`, the second one with a continuing `in` + `zoom`.
- `type`: `dissolve` · `dip_black` · `dip_white` · `flash` · `whip` (approximated with the xfade `hblur`). `align`: `after`
  uses the spare tail of the previous clip (default; lip-sync scenes do not move), `center` needs the next segment to have `in ≥ dur/2`.
- `why` (in `transitions[]`, written by make-edl.py): a note on why the transition was suggested; not read by the scripts.

## Targets per template (R2 §5.3, measured on 3 Novi MVs)

| Metric | Template A (multi-scene ballad) | Our MVs today |
|---|---|---|
| shots/minute | 15–24 | 8–18 |
| median shot | 1.9–3.2 s (gate ≤3.5 s) | 3.1–6.8 s |
| shot length CV | 0.8–1.0 (gate ≥0.6) | 0.38–0.51 |
| soft transitions | 30–60 % of seams (gate ≥3) | 0 % |

Editing alone does not create a real long–short rhythm (CV stays ~0.37); the rhythm has to exist at generation: 2–3
uneven shots per scene + 4–6 inserts of 1–2 s (NG2-05). Cutting on the beat is a hygiene gate (≥50 %), not a "wow"
measure (NG2-03).

## Hand rules (R2 §5.1)

- T2 cut on the strong-beat markers; lip-sync scenes do not slide against the sound.
- T3 cut on action: drop 0.3–0.75 s at the start if the picture is still; end a shot while the character IS moving (NG2-07).
- T4 an uncut take ≥5 s: punch in 120–130 % on exactly one beat, split at 1/3 or 2/3 — do not overdo it, the trick shows (NG2-05, NG2-08).
- T5 transitions: end of a slow phrase / change of verse → dip to black 0.4–0.8 s or dissolve 0.5–1 s; into the chorus a
  white flash of 2–6 frames; at most 4–6 devices per song (NG2-09).
- T6 one speed ramp at the climax (0.5× for 1–2 bars then 1.5× ~0.35 s into the seam) — not in `assemble-mv.py` yet.
- Template A does NOT use: whip, jump cuts, dense flashes, glitch/VHS, light leaks firing all the time (NG3-05, NG3-06). At most one leak,
  1.5–2 s covering exactly one cut.
- It looks cheap when: every cut is a dip; dissolves >1.5 s mid-phrase; dissolving two faces; flash >1 per phrase (NG3-05).
- End of the song: fade to black over 1–2 s on the last note (NG2-15, stage 0 D9) — add a `dip_black` at the end or a fade at export.
- The rhythm of our MVs is decided by the scene-splitting code, not by the words (SP-25, RS1-39) — to go faster, split the scenes differently in the storyboard.
- The 180° rule has no rule at any layer yet (RS1-32): check eye lines at important seams by eye.

## Measure

`$VENV -I .claude/skills/mv-clip-qa/scripts/measure-cuts.py edit/mv.mp4 --out qa/cuts.json --audio <song>`
(VENV = the repo's `.venv/bin/python` — Windows `.venv/Scripts/python.exe` — installed from `requirements.txt`). The
machine cut count is a lower bound; slow dissolves can be missed (NG2-14, MQ2-45). mv-clip-qa `publish-gate.py` already calls it.
