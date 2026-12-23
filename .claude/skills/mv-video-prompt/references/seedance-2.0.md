# Seedance 2.0 (`seedance-2.0`, `-fast`, `-mini`) — Standard lane

Sources: the vendor's Seedance 2.0 notes, `cremi video --help`, the workflow's own tests and the recipe book.

## Shot-mark syntax

```text
Format: 8.336 seconds, three shots, hard cuts at 1.672 and 6.664 s, real-time motion.
0-1.672s: Close-up on the jacket at shoulder height, the camera holds still. …; wind against the mesh.
1.672-6.664s: a medium shot from inside the kitchen, the camera follows @Image 1 (Walt) …
```
- Seconds within the scene, no space before `s`, up to 3 decimals. Process v1 §04 writes the same idea as "Scene 2 (2.8–6.9 s)".
- **No** "Downbeats at …" and no "at 3.6 s" inside a shot: the model hits only ≈11 % of such marks (MS-10, MQ2-14). Keep the cut times in Format.
- Seedance follows the NUMBER of shots but misses some planned cuts (STD-03); rewording the cut instruction does not help. Fewer cuts inside a clip is safer; a cut that must land on the beat → make it a seam between two clips (STD-34, STD-46). Shot count per lane is still pending (MS-11).
- Writing Shot 1 / Shot 2 / Shot 3 along the timeline is what the vendor docs say; grid artefacts come from STATIC shot blocks, not from MANY blocks (PD-65).
- One provider channel merges several shots into one camera move while others give the right 3–4 shots (AB-33) — the CLI does not let you pick the channel.

## Text budget

- No known hard cap; a 10,810-character prompt still ran (PD-39) → the script uses 10,810 as the safe cap. Do not squeeze it to 4,000: motion direction falls out.
- Suggested shot-text range 400–800 words (warning, not blocking; MS-01). Dry run 2026-11-25: 2,587–3,610 characters.

## Reference images and first frame

The two modes **exclude each other** (MQ2-28):
| `--mode` | CLI | References | What you lose |
|---|---|---|---|
| `ref` (default) | `--ref-image <sheet…>` (≤9) | `@Image 1 is the character sheet for Walt, …` | the clip does not open on any given image |
| `first-frame` | `--image <frame>` (+ `--end-image`) | `@Image 1 is the scene's opening frame. It shows Walt and …` | **the sheet-based identity lock** |

- `@Name` becomes `@Image N (Name)`: the asset-mask rule forbids bare names, the ambiguity rule wants a noun right after the label.
- The vendor advises 4–5 assets in total (1–2 images of people + 1 scene image + …), the asset that must be most exact first; >4 reference people get unstable (MQ2-05). The script orders: people → outfits → scene image → place → objects.
- Multi-person scenes facing camera: strong position binding ("the character on the left wears …") + a fixed camera.
- Models that take a last frame: only `seedance-2.0` (not `-fast`, `-mini`), `kling-2.5-turbo-pro`, `kling-3.0-standard`.
- `seedance-2.0-mini-avis` was removed from `list_video_models` (2026-11-25, CLI 0.6.0); the (new) `seedance-2.0-mini` treats `image_url` as a first frame like 2.0.
- Reference audio (≤3) is free per the list; the music inside the clip drifts from the original song — always put the original music back in the edit (AB-32).

## Lines that must be there (assembled by the script)

- `Style:` one sentence; `References:` + a note that the images are design references only and never appear in the video (ref mode).
- A short identity lock; `Format:`.
- The eight elements the vendor expects (PD-46): exact subject · action detail · scene/environment · light and tone · camera movement · style · image quality · constraints. Expression is a layer inside every shot.
- Non-singing scene with people: a closed-mouth line (the emotion plays out in eyes, posture and hands).
- "Opening state: …" / "Closing state: …" from the `State:` line.
- Tail: "Faces stay stable and undistorted with clear features; bodies stay in solid contact with the objects they touch." (written positively, no "4K HD, rich details") · a natural-weight motion line · a one-object-per-prop line when there is an element · a one-line duplicate guard · "Keep the picture subtitle-free: no captions, watermark or on-screen text." (PD-48).

## Lines not to write

- "4K HD, rich details" (R1 T5, R4 Q6).
- Equipment names ("locked tripod"): Seedance 2.0 has drawn the tripod into the frame (RS1-20).
- Two camera moves in one shot; explosive movement (PD-48). Prefer slow, continuous motion.
- "hard cut" mid-beat in the shot text: it tends to morph; mid-beat, name the kind of transition (AB-09).
- Negatives against panel splits ("no panel cuts"): write "an unbroken push-in" (PD-41).
- Negative prompt: not in the schema (MQ2-06).
- Seed: the CLI does not take one; the provider path ignores the seed (AB-28); keeping the seed does not keep the composition (AB-26).

## Price

Live price: `cremi models --type video` / `--quote` — not copied into the repo. Dry-run quote 2026-11-25
(`seedance-2.0` 720p): 5 s = 119, 7 s = 167, 9 s = 214 cr. MV #1's 228 s ≈ 5,400 cr at 720p (skill analysis §0).
