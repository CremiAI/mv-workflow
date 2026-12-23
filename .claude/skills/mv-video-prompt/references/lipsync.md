# Lip-sync (provisional section — becomes its own skill once we make an MV with singing)

MV #1 has no lip-sync (template A; hits show a singing mouth only 0–4 % of the time, Process v1 §02). Sources: the
workflow's own lip-sync tests, the lipsync-audio layer of the recipe book, agreed table MS-02, MS-04, MA-15, MC-01.

## When a scene sings

- The singing ratio is a ROUGH GUIDE; a concept with its own singing rule wins (DEC-02, MC-01). A real storytelling MV lip-syncs ~40 % of the time with vocals, a performance MV ~90 % (RS1-02); 55–60 % is the middle ground (RS1-01).
- Lip-sync does not reduce motion or raise re-renders; do not lower the ratio to "save" motion (RS1-13).
- A scene where the person driving the change ≠ the singer, or that needs a wide frame / high camera: do not force singing, or split a separate shot for the action (RS2-10, RS1-14).
- Voice gender differs from the character the client declared: the client wins, that scene does not lip-sync (PD-19).
- Avoid singing scenes where ≥2 people must all show their faces clearly (RS1-24).

## Cutting the vocal slices

- `--audio` 2–15 s per clip, total ≤15 s (`cremi video --help`). Cut a WAV (`pcm_s16le`, `.wav` extension), as long
  as the CLIP (ceil, 4–15 s), from the mix:
  `python3 -I .claude/skills/mv-video-prompt/scripts/cut-audio-slices.py mv/<slug>` → `clips/audio/<id>.wav` + `slices.json` →
  `cremi upload clips/audio/S07.wav --json` → URL into `--audio`.
- **The slice opens exactly at the vocal entry, not at the scene edge inside a silence** (R5 section 7, NG5-01; measured
  on H3, Seedance not measured). Early lip-sync is caused by the silence before the vocal entry: the model opens
  the mouth 0.4–0.9 s before the vocals. A slice that opens right at the vocal entry: test scene T1 +756/+768 → −57/−393
  ms, T2 +476 → +71 ms. `<d>` (−10/−7 ms) and mp3 instead of WAV (−13/−5 ms) make no difference. Timestamps in the
  prompt, trimming the lead-in and a 20-step graph do not fix it.
  The script computes the edge (vocal entry − 50 ms, a gap < 0.15 s is left alone) and writes `slices.json`;
  build-video-prompts shifts the shot marks, mv-edit holds the clip's first frame over the pre-vocal gap, the cut does
  not move.
- A singing scene holds no silence ≥3 s (the model keeps the mouth singing through the silence).
- The audio inside the clip is the model's re-creation and drifts from the original song: always mux the original song back in the edit (AB-32, MQ2-17).
- Provider rejects the audio: resending it unchanged only gets through about half the time; the way out is rendering without music and fixing the lips afterwards (MQ2-29).

## Framing singing shots — keep them close and calm (MS-04, MS-02, RS1-12, RS1-17, RS1-18, STD-44)

Lip-sync holds up when the model sees one big face turned mostly to the camera, little action and a quiet camera — and
MiniMax H3 moves the lips of every face in the picture. So a sung shot is tight and steady; wide frames, dance,
orbits and crowds belong to the visual scenes on either side. A lip-sync scene has one or two shots.

- **Who is visible:** just the singer(s) of that line. Everyone else is outside the frame, facing away or blurred, and
  the shot text states it — telling the model their lips are closed is not enough to keep them from mouthing (RS1-18).
- **Shot size:** medium (waist up) as the default, so the mouth reads and the hands and mic fit. Go to a medium
  close-up or close-up for a tender line or the hook; the face fills at least 15 % of the frame height (STD-44; a face
  above 5 % of the frame area matched the lips 7/10 vs 4/10, RS1-17). Knees-up medium-wide is as far as it goes — no
  wide, no full figure.
- **Camera:** locked, a slow push-in, or a slow soft drift. No orbit, crane, whip pan, pull-back, tracking move, fast
  move or shaky handheld.
- **Body:** no dancing, running, jumping, spinning or walking at the camera; the line is carried by a turn of the
  head, a sway of the shoulders or a hand on the mic.
- **Face:** turned to the camera, at most about 30° off; no profile, no back of the head, no looking away. Keep hands,
  hair and glasses off the mouth; the mic head stays under the chin.
- One framing holds a whole sung line (RS1-12): pick the shot plan whose cuts fall BETWEEN lines.
- A line sung while the story moves on: frame the singer waist-up holding the action in their hands. A second
  person's moment gets a shot between lines or a visual scene — never cut away from the singer mid-line (RS1-06, RS1-09).
- Back-to-back sung shots change size: medium then medium close-up, or the other way round.
- A hero frame on a sung line keeps the gesture inside a waist-up shot (an arm or a prop lifted into frame); a
  hook move that needs the whole body belongs in a shot nobody sings in (MS-02).
- Many cuts to a close-up in singing scenes come from the prompt itself: do not schedule "hard cut at X s → medium
  close-up" on every sung line (RS1-10).
- When the storyboard wants more from a sung shot (a wide, a dance, a second face), write the close-and-calm version
  and tell the user which shot you toned down.

## The singing line (AB-10, AB-11, MQ1-01, MQ2-20)

- In a shot with ≥¼ s of a sung line: `sings the line` is **the main action, its own sentence, placed first**, not tucked into a subordinate clause (AB-10). Put singing shots early in the scene, face close to camera (AB-11).
- Name the lip-sync plainly and firmly ("with exact lip-sync, each word clearly formed"). "subtle / gentle / soft
  lip-sync" is an OFF switch: 0/12 frames with a moving mouth (MQ1-01).
- Tie the singing to one person: "@Image 1 (Mai) sings to the audio with exact lip-sync." A singing line with no subject in a multi-person scene lets the model pick the singer (MQ2-20). Duet: "@A sings first, then @B; a mouth moves only while that person's voice is heard."
- The silent person: "@B listens, mouth closed." — describe what is seen, do not write "does not sing".
- Do not copy the lyrics into the shot text. The script adds them in one of two forms: Seedance, and H3 WITH a scene
  image ⇒ one line "Lyrics sung in the attached audio, word for word: …", no `<d>`; H3 with design sheets only ⇒ the
  Ref2VA format, lyrics in `<d>…</d>` on the shot with `"sings": true`. Keep the lyrics in their original language.
  Measured in R5: neither form lip-syncs early.
- Singing shot: no slow motion (MA-21). Non-singing scenes of Lipsync/Live may open the mouth (laughing, cheering, shouting), they just do not mouth lyrics; No Lip-Sync keeps mouths closed (MA-15).

## In storyboard.json

```json
"performance": "lipsync",
"video": {"shots": [{"text": "a medium close-up of @Mai at the window, the camera holds still. @Mai sings the line with exact lip-sync, each word clearly formed; her shoulders lift on the breath", "sound": "", "sings": true}]}
```
Assemble: `build-video-prompts.py … --scene S07 --model minimax-h3 --audio https://…/S07.wav --quote`. Compare the price of
another model / no audio: `--quote-only` (writes no job; a job without audio may not overwrite a job with audio for the
same scene, unless `--force`).
After rendering: the safety net `mv-edit/scripts/measure-lipsync-offset.py` measures each clip and only compensates clips still off by ≥ 80 ms.

## Measuring (not a gate)

An audio-match score only checks whether the clip carries the right song (STD-43). Ruler for before/after a fix:
STD-48 (relative ranking). Always look with your own eyes before concluding a clip is mute (AB-11). The 0.90 threshold
on that ruler was rejected: do not use it (MQ2-18).

## Still missing

Dedicated lip-sync models (OmniHuman, sync.so) are not in the CLI. Long-term direction, not measured: generate the action first, fix the lips in post only on shots with a big enough face (RS1-24).
