# "Ready to publish" gate (stage 0 §3 + Workflow v1 §06)

Failing one gate ⇒ do not publish. Once every gate passes, score the 10 items 0/1/2; pass at ≥14/20.

## Six gates

| # | Gate | Threshold | Measured by |
|---|---|---|---|
| C1 | The song passes a blind listen | 3 people listen without picture: ≥2 listen to the end and want to hear it again; the theme fits in one sentence; hook before 0:45 | people |
| C2 | The MV is exactly as long as the song | the video does not end before the song | `publish-gate.py` |
| C3 | No visible defects | 0 frames of reference grid, watermark, garbled text in the picture; no unintended black/frozen frames >1 s | machine (black, frozen, grid) + eyes |
| C4 | No off-sync lip-sync | a clearly singing mouth ≤5 % of the running time; more than that must match the sound | eyes (no automatic lip-correction score — MQ2-18) |
| C5 | Policy | AI content disclosed; no real artist's face/voice; a visual idea of its own for the song | people |
| C6 | Technical | ≥1080p 16:9; audio not distorted, no crackle | `publish-gate.py` (+ ears) |

## Numeric gates of Workflow v1 §06

| Aspect | Passes when | Measured |
|---|---|---|
| Colour | black p1 ≥2 · white p99 ≤200 · sharp area ≤30 % · sd L* ≥8 | R1 `measure-color.py` (inside `publish-gate.py`) |
| Cuts | on the beat ≥50 % · median shot ≤3.5 s · CV ≥0.6 · ≥3 soft transitions | R2 `measure-cuts.py` (lower bound) |
| Face | the main character's face ≥2.5 % of the frame in scenes where the person must be recognised; smaller only for a deliberate back view/silhouette | R4 face comparison script (YuNet + SFace) or eyes |
| Text | off the sound ≤0.15 s · height ≥5 % of the frame · not over faces · ≤3 flashes/second · ≤1 leak | ears + eyes (when there is a text layer) |

The cut gate applies to template A; template B (one take) skips the cut gate, the loop seam is checked by eye.

## Ten items (0 fail · 1 partial · 2 pass)

| # | Item | Pass (2) |
|---|---|---|
| D1 | Opening | motion within ≤1 s; black ≤1 s; a name card over moving picture ≤8 s |
| D2 | Lyric text | in sync ±0.3 s; spelled right; height ≥5 % of the frame; off when the vocals stop (template A: only a title card ⇒ score the title card) |
| D3 | One palette | 2 main hues ≥70 % of the coloured area; the accent is on the character |
| D4 | Rhythm fits the template | template A (multi-scene): median 1.5–4.5 s per scene, no unintended take >8 s · template B (one take): camera still/slow drift, loop seam not visible |
| D5 | Character | recognisable at once through ≥2 anchors (hat, shirt, dog…) in every scene with people, or deliberately no face |
| D6 | The picture tells the lyrics | the objects/places in the song title and chorus are on screen |
| D7 | Shot size follows the emotion | private sadness: ≥40 % of the running time in close-up; healing/openness: ≥50 % wide shots or no faces |
| D8 | Nothing jarring | 0 visibly warped faces/hands at normal speed |
| D9 | Ending | a fade or a light scene on the last note; no abrupt cut |
| D10 | 9:16 version | text and character inside the safe area when cropped vertically |

The original stage 0 D4 table says "A: one take / B: median 1.5–4.5 s" — the opposite of the Workflow v1 template names;
here it is written by content (multi-scene vs one take). The machine count for D4 is a lower bound (MQ2-35): also check on
the contact sheet.

## Blind comparison (stage 0 §3.3)

The first 30 s of your MV vs the first 30 s of a hit with the same template, same genre, no titles, same loudness. 5
people: "Which would you keep watching?" and "Which looks like cheap AI?". Passes: picked to keep watching ≥2/5 and
called cheap ≤2/5. Write down the viewers' exact words in the difficulties log. `blind-compare.py` builds the pair;
template A MV #1 is compared with Novi `9zCLK3u9V70`.
